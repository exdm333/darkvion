import asyncio
import logging
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlsplit
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from aiogram.utils.token import TokenValidationError
from aiohttp import ClientError, web
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from ..core import settings
from ..database.models import SupportMessage, User
from ..database.session import async_session

LOG = logging.getLogger(__name__)
PRIVATE = {"Cache-Control": "private, no-store"}
AUTH = "X-Telegram-Init-Data"
MAX_BODY = 2000
PAGE_SIZE = 20
MAX_ATTEMPTS = 5


def now():
    return datetime.now(timezone.utc)


def support_item(row, *, admin=False):
    item = {
        "id": row.id, "body": row.body, "created_at": row.created_at.isoformat(),
        "status": "closed" if row.closed_at else "open",
    }
    if admin:
        item.update(
            telegram_id=str(row.telegram_id),
            notification="sent" if row.notified_at else
            "failed" if row.notification_attempts >= MAX_ATTEMPTS else "pending",
        )
    return item


async def json_object(request, keys):
    if request.content_type != "application/json":
        raise web.HTTPUnsupportedMediaType()
    if not request.content_length or not 0 < request.content_length <= 16384:
        raise web.HTTPBadRequest()
    try:
        data = await request.json()
    except (ValueError, UnicodeError):
        raise web.HTTPBadRequest() from None
    if not isinstance(data, dict) or set(data) != keys:
        raise web.HTTPBadRequest()
    return data


def list_query(request, scope):
    before = request.query.get("before")
    if before is not None:
        if not (before.isascii() and before.isdecimal() and 0 < len(before) <= 10
                and 0 < int(before) <= 2147483647):
            raise web.HTTPBadRequest()
        scope = scope.where(SupportMessage.id < int(before))
    return scope.order_by(SupportMessage.id.desc()).limit(PAGE_SIZE + 1)


def items_response(rows, *, admin=False):
    items = [support_item(row, admin=admin) for row in rows[:PAGE_SIZE]]
    return web.json_response(
        {"items": items, "next": items[-1]["id"] if len(rows) > PAGE_SIZE else None}, headers=PRIVATE,
    )


def setup_support(app, telegram_user_id, profile_user, authorize, *, worker=True):
    async def own_messages(request):
        uid = telegram_user_id(request.headers.get(AUTH, ""))
        async with async_session() as session:
            await profile_user(session, uid)
            scope = select(SupportMessage).where(SupportMessage.telegram_id == uid)
            rows = (await session.scalars(list_query(request, scope))).all()
        return items_response(rows)

    async def submit(request):
        uid = telegram_user_id(request.headers.get(AUTH, ""))
        data = await json_object(request, {"body", "client_id"})
        body = data["body"]
        if not isinstance(body, str) or not 1 <= len(body := body.strip()) <= MAX_BODY:
            raise web.HTTPBadRequest()
        if "\x00" in body:
            raise web.HTTPBadRequest()
        try:
            body.encode("utf-8")
            client_id = UUID(data["client_id"])
        except (TypeError, ValueError, AttributeError):
            raise web.HTTPBadRequest() from None
        async with async_session.begin() as session:
            # Serialize quota and idempotency checks for this sender across panel instances.
            await session.scalar(select(User.id).where(User.telegram_id == uid).with_for_update())
            await profile_user(session, uid)
            row = await session.scalar(select(SupportMessage).where(
                SupportMessage.telegram_id == uid, SupportMessage.client_id == client_id,
            ))
            if row is not None:
                if row.body != body:
                    raise web.HTTPConflict()
                return web.json_response(support_item(row), headers=PRIVATE)
            count = await session.scalar(select(func.count()).select_from(SupportMessage).where(
                SupportMessage.telegram_id == uid,
                SupportMessage.created_at >= now() - timedelta(minutes=10),
            ))
            if count >= 5:
                raise web.HTTPTooManyRequests(headers={"Retry-After": "600"})
            row = SupportMessage(telegram_id=uid, client_id=client_id, body=body)
            session.add(row)
            await session.flush()
            item = support_item(row)
        return web.json_response(item, status=201, headers=PRIVATE)

    async def admin_messages(request):
        authorize(request.headers.get(AUTH, ""))
        status = request.query.get("status", "all")
        if status not in {"all", "open", "closed"}:
            raise web.HTTPBadRequest()
        scope = select(SupportMessage)
        if status == "open":
            scope = scope.where(SupportMessage.closed_at.is_(None))
        elif status == "closed":
            scope = scope.where(SupportMessage.closed_at.is_not(None))
        async with async_session() as session:
            rows = (await session.scalars(list_query(request, scope))).all()
        return items_response(rows, admin=True)

    async def change_status(request):
        authorize(request.headers.get(AUTH, ""))
        item_id = int(request.match_info["item"])
        if not 0 < item_id <= 2147483647:
            raise web.HTTPNotFound()
        data = await json_object(request, {"status"})
        if data["status"] not in ("open", "closed"):
            raise web.HTTPBadRequest()
        async with async_session.begin() as session:
            row = await session.get(SupportMessage, item_id, with_for_update=True)
            if row is None:
                raise web.HTTPNotFound()
            row.closed_at = (row.closed_at or now()) if data["status"] == "closed" else None
            item = support_item(row, admin=True)
        return web.json_response(item, headers=PRIVATE)

    app.router.add_get("/api/me/support", own_messages)
    app.router.add_post("/api/me/support", submit)
    app.router.add_get("/api/admin/support", admin_messages)
    app.router.add_patch(r"/api/admin/support/{item:[0-9]{1,10}}", change_status)
    if worker:
        app.cleanup_ctx.append(notification_context)


def notification_keyboard():
    try:
        url = urlsplit(settings.ADMIN_WEBAPP_URL)
    except ValueError:
        return None
    if url.scheme != "https" or not url.netloc:
        return None
    link = urljoin(settings.ADMIN_WEBAPP_URL, "/admin?view=support")
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Открыть поддержку", web_app=WebAppInfo(url=link)),
    ]])


async def notify_one(bot):
    async with async_session.begin() as session:
        row = await session.scalar(select(SupportMessage).where(
            SupportMessage.notified_at.is_(None),
            SupportMessage.notification_attempts < MAX_ATTEMPTS,
            SupportMessage.next_notification_at <= now(),
        ).order_by(SupportMessage.next_notification_at, SupportMessage.id).limit(1)
            .with_for_update(skip_locked=True))
        if row is None:
            return False
        row.notification_attempts += 1
        delay = 15 * 2 ** (row.notification_attempts - 1)
        try:
            async with asyncio.timeout(5):
                await bot.send_message(settings.OWNER_ID, f"Новое обращение Darkvion №{row.id}.",
                                       reply_markup=notification_keyboard())
        except TelegramRetryAfter as exc:
            delay = max(delay, exc.retry_after)
        except (TelegramAPIError, ClientError, TimeoutError):
            pass
        else:
            row.notified_at = now()
            return True
        row.next_notification_at = now() + timedelta(seconds=delay)
        if row.notification_attempts >= MAX_ATTEMPTS:
            LOG.warning("Telegram support notice failed for item %s", row.id)
        return True


async def notification_loop():
    if settings.OWNER_ID <= 0:
        return
    try:
        client = Bot(settings.BOT_TOKEN.get_secret_value())
    except TokenValidationError:
        LOG.warning("No valid bot token for support notifications")
        return
    async with client as bot:
        while True:
            try:
                pending = await notify_one(bot)
            except (SQLAlchemyError, OSError):
                # The panel may come up before the migration or while PostgreSQL is restarting.
                LOG.warning("Support notification queue is unavailable")
                await asyncio.sleep(30)
            else:
                await asyncio.sleep(0.5 if pending else 3)


async def notification_context(app):
    task = asyncio.create_task(notification_loop())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
