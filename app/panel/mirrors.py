import asyncio
import base64
import re
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.utils.web_app import parse_webapp_init_data
from aiohttp import web
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..core import settings
from ..database.models import Mirror, User
from ..database.session import async_session
from ..services.mirrors import cipher
from .promos import json_object, PRIVATE

# https://core.telegram.org/bots/webapps#validating-data-for-third-party-use
TELEGRAM = Ed25519PublicKey.from_public_bytes(bytes.fromhex(
    "e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d"))
mirror = ContextVar("verified_mirror", default=None)


def signed_launch(bot_id, raw):
    # A mirror owner knows their own HMAC secret. Only Telegram can sign this payload.
    pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True)
    data = dict(pairs)
    if len(data) != len(pairs) or any(not re.fullmatch(r"\w+", k) or "\n" in v for k, v in pairs):
        raise ValueError
    signature = data.pop("signature")
    data.pop("hash")
    check = "\n".join(f"{key}={value}" for key, value in sorted(data.items()))
    try:
        TELEGRAM.verify(base64.urlsafe_b64decode(signature + "=="), f"{bot_id}:WebAppData\n{check}".encode())
    except InvalidSignature:
        raise ValueError from None
    return parse_webapp_init_data(raw)


@web.middleware
async def mirror_context(request, handler):
    bot_id = request.headers.get("X-Mirror-Id")
    if not bot_id:
        return await handler(request)
    if not (request.path == "/api/me" or request.path.startswith("/api/me/")):
        raise web.HTTPForbidden()
    if request.path == "/api/me/mirror" or request.method == "POST" and request.path.startswith("/api/me/premium/"):
        raise web.HTTPForbidden()
    if not re.fullmatch("[1-9][0-9]{0,15}", bot_id):
        raise web.HTTPUnauthorized()
    async with async_session() as session:
        row = (await session.execute(select(Mirror.bot_id, Mirror.username)
            .join(User, User.telegram_id == Mirror.owner)
            .where(Mirror.bot_id == int(bot_id), Mirror.enabled, ~User.is_blocked,
                   Mirror.state.not_in(["invalid", "conflict"])))).one_or_none()
    if not row:
        raise web.HTTPUnauthorized()
    ctx = mirror.set(row)
    try:
        return await handler(request)
    finally:
        mirror.reset(ctx)


async def register(uid, token):
    if (not isinstance(token, str) or not re.fullmatch(r"[1-9][0-9]{0,15}:[\w-]{25,100}", token, re.ASCII)
            or token.split(":")[0] == settings.BOT_TOKEN.get_secret_value().split(":")[0]):
        raise web.HTTPBadRequest()
    try:
        async with asyncio.timeout(8), Bot(token) as bot:
            info = await bot.get_me()
            if info.id != bot.id or (await bot.get_webhook_info()).url:
                raise web.HTTPConflict()
    except (TelegramAPIError, TimeoutError, ValueError):
        raise web.HTTPBadRequest() from None
    return Mirror(owner=uid, bot_id=info.id, username=info.username,
                  encrypted=cipher().encrypt(token.encode()).decode())


def setup_mirrors(app, telegram_user_id, profile_user):
    async def manage(request):
        uid = telegram_user_id(request.headers.get("X-Telegram-Init-Data", ""))
        async with async_session() as session:
            await profile_user(session, uid)
            row = await session.scalar(select(Mirror).where(Mirror.owner == uid))
            if request.method == "POST":
                if row:
                    raise web.HTTPConflict()
                await session.commit()
                row = await register(uid, (await json_object(request)).get("token"))
                session.add(row)
                try:
                    await session.commit()
                except IntegrityError:
                    raise web.HTTPConflict() from None
            elif request.method in ("PATCH", "DELETE"):
                if not row:
                    raise web.HTTPNotFound()
                if request.method == "DELETE":
                    await session.delete(row)
                    row = None
                else:
                    enabled = (await json_object(request)).get("enabled")
                    if type(enabled) is not bool:
                        raise web.HTTPBadRequest()
                    row.enabled = enabled
                    row.state = "starting" if enabled else "paused"
                    row.heartbeat = None
                await session.commit()
            if not row:
                return web.json_response(None, headers=PRIVATE)
            state = row.state
            if state == "online" and row.heartbeat < datetime.now(timezone.utc) - timedelta(seconds=75):
                state = "retry"
            return web.json_response(dict(username=row.username, enabled=row.enabled, state=state,
                id=row.bot_id), headers=PRIVATE)

    for method in ("GET", "POST", "PATCH", "DELETE"):
        app.router.add_route(method, "/api/me/mirror", manage)
