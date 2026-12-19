import argparse

import asyncio
import re
from collections import OrderedDict
from datetime import timedelta
from pathlib import Path
from time import monotonic, time

from aiohttp import ClientError, web
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.utils.web_app import safe_parse_webapp_init_data
from sqlalchemy import String, case, cast, func, or_, select, update

from .messages import LABELS, describe, download_file
from ..core import settings
from ..database.models import Message, User
from ..database.session import async_session, engine

STATIC = Path(__file__).with_name("static")
PAGE_SIZE = 30


def authorize(raw: str) -> None:
    token = settings.BOT_TOKEN.get_secret_value()
    if not token or not raw:
        raise web.HTTPUnauthorized()
    try:
        data = safe_parse_webapp_init_data(token, raw)
    except (ValueError, TypeError, KeyError, OverflowError):
        raise web.HTTPUnauthorized() from None
    if not -30 <= time() - data.auth_date.timestamp() <= 1800:
        raise web.HTTPUnauthorized()
    if not data.user or data.user.id != settings.OWNER_ID:
        raise web.HTTPForbidden()


class AvatarCache:
    def __init__(self):
        self.entries = OrderedDict()
        self.slots = asyncio.Semaphore(3)
        self.retry_after = 0

    async def get(self, uid: int) -> bytes | None:
        async with self.slots:
            expires, photo = self.entries.get(uid, (0, None))
            if expires > monotonic():
                self.entries.move_to_end(uid)
                return photo
            if self.retry_after > monotonic():
                return None
            try:
                async with asyncio.timeout(6):
                    photo = await self.download(uid)
            except TelegramRetryAfter as exc:
                self.retry_after = monotonic() + exc.retry_after
                return None
            except (TelegramAPIError, TimeoutError, ValueError, ClientError):
                photo = None
            self.entries[uid] = (monotonic() + (900 if photo else 60), photo)
            self.entries.move_to_end(uid)
            if len(self.entries) > 256:
                self.entries.popitem(last=False)
            return photo

    @staticmethod
    async def download(uid: int) -> bytes | None:
        async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
            result = await bot.get_user_profile_photos(user_id=uid, limit=1)
            if not result.photos or not result.photos[0]:
                return None
            thumbnail = min(result.photos[0], key=lambda size: size.width)
            if (thumbnail.file_size or 0) > 512_000:
                return None
            stream = await bot.download(thumbnail.file_id)
            return stream.read(512_000) if stream else None


AVATARS = web.AppKey("avatars", AvatarCache)


async def avatar(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    uid = int(request.match_info["uid"])
    if uid >= 2**63:
        raise web.HTTPNotFound()
    async with async_session() as session:
        if not await session.scalar(select(User.id).where(User.telegram_id == uid)):
            raise web.HTTPNotFound()
    photo = await request.app[AVATARS].get(uid)
    return web.Response(status=200 if photo else 204, body=photo, content_type="image/jpeg",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


# Rolling windows use short, equally sized buckets. Other periods use DB calendar days.
WINDOWS = {"1h": (12, 5), "3h": (12, 15), "6h": (12, 30), "12h": (12, 60), "1": (24, 60)}


async def stats(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    days = request.query.get("days", "7")
    if days not in WINDOWS and days not in {"3", "7", "14", "30", "90", "180", "365"}:
        raise web.HTTPBadRequest()
    async with async_session() as session:
        now, today = (await session.execute(select(func.now(), func.current_date()))).one()
        if days in WINDOWS:
            count, minutes = WINDOWS[days]
            step = timedelta(minutes=minutes)
            start = now - count * step
        else:
            count, minutes = int(days), 0
            step = timedelta(days=1)
            start = today - (count - 1) * step
        series = []
        for model in (User, Message):
            created = model.created_at
            bucket = func.date_bin(step, created, start) if minutes else func.date(created)
            result = await session.execute(select(bucket, func.count()).where(
                created >= start, created < now).group_by(bucket))
            counts = dict(result.all())
            series.append([counts.get(start + i * step, 0) for i in range(count)])

        async def groups(column, *criteria):
            result = await session.execute(select(column, func.count()).where(
                *criteria).group_by(column).order_by(func.count().desc()))
            return result.all()

        languages = await groups(User.language_code)
        types = await groups(Message.content_type, Message.created_at >= start, Message.created_at < now)
        leaders = (await session.execute(
            select(Message.telegram_id, func.count(), func.count().over())
            .where(Message.created_at >= start, Message.created_at < now).group_by(Message.telegram_id)
            .order_by(func.count().desc(), Message.telegram_id).limit(10)
        )).all()
        blocked = await session.scalar(select(func.count()).select_from(User).where(User.is_blocked))
        messages = await session.scalar(select(func.count()).select_from(Message))
    return web.json_response(dict(
        start=start.isoformat(), minutes=minutes, users=series[0], messages=series[1], blocked=blocked,
        total=sum(n for _, n in languages), stored=messages, accounts=leaders[0][2] if leaders else 0,
        languages=[list(r) for r in languages], types=[list(r) for r in types],
        leaders=[[uid, n] for uid, n, _ in leaders],
    ), headers={"Cache-Control": "no-store"})


def profile_id(request: web.Request) -> int:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    uid = int(request.match_info["uid"])
    if not 0 < uid < 2**63:
        raise web.HTTPNotFound()
    return uid


def participants(uid):
    outgoing = Message.sender_data["telegram_id"].astext == str(uid)
    peer = case((outgoing, Message.recipient_data), else_=Message.sender_data)
    return outgoing, peer, peer["telegram_id"].astext


async def attachment(request: web.Request) -> web.Response:
    uid = profile_id(request)
    mid = int(request.match_info["mid"])
    if not 0 < mid < 2**31:
        raise web.HTTPNotFound()
    _, _, peer_id = participants(uid)
    async with async_session() as session:
        record = (await session.execute(select(Message.content_type, Message.message_data).where(
            Message.telegram_id == uid, Message.id == mid, peer_id == request.match_info["peer"]
        ))).one_or_none()
    if not record:
        raise web.HTTPNotFound()
    return await download_file(*record, request.query.get("preview") == "1")


async def conversations(request: web.Request) -> web.Response:
    uid = profile_id(request)
    try:
        before = int(request.query["before"]) if "before" in request.query else None
    except ValueError:
        raise web.HTTPBadRequest() from None
    if before is not None and not 0 < before < 2**31:
        raise web.HTTPBadRequest()

    outgoing, peer, peer_id = participants(uid)
    selected = request.match_info.get("peer")
    base = select(Message).where(Message.telegram_id == uid, peer_id.is_not(None))
    if selected is None:
        # Page by the newest record in each conversation, not by individual messages.
        ranked = base.with_only_columns(
            Message.id, Message.created_at, peer.label("peer"),
            func.count().over(partition_by=peer_id).label("count"),
            func.row_number().over(partition_by=peer_id, order_by=Message.id.desc()).label("rank"),
        ).subquery()
        stmt = select(ranked).where(
            ranked.c.rank == 1, ranked.c.id < before if before else True).order_by(ranked.c.id.desc())
    else:
        stmt = base.with_only_columns(
            Message.id, Message.created_at, outgoing.label("outgoing"),
            Message.content_type, Message.message_text,
            Message.message_data, Message.telegram_message_id,
        ).where(peer_id == selected, Message.id < before if before else True).order_by(Message.id.desc())

    async with async_session() as session:
        rows = (await session.execute(stmt.limit(PAGE_SIZE + 1))).mappings().all()
    items = []
    for row in rows[:PAGE_SIZE]:
        item = {"id": row.id, "date": row.created_at.isoformat()}
        if selected is None:
            person = row.peer
            name = " ".join(filter(None, (person.get("first_name"), person.get("last_name"))))
            item.update(peer=str(person["telegram_id"]), name=name, username=person.get("username"),
                        count=row["count"])
        else:
            item.update(date=row.message_data.get("sent_at") or item["date"],
                        outgoing=row.outgoing, type=row.content_type,
                        label=LABELS.get(row.content_type, row.content_type),
                        number=row.telegram_message_id,
                        text=row.message_text or row.message_data.get("caption"),
                        meta=describe(row.content_type, row.message_data))
        items.append(item)
    return web.json_response({"items": items, "more": len(rows) > PAGE_SIZE},
                             headers={"Cache-Control": "private, no-store"})


async def edit_user(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    try:
        uid = int(request.match_info["uid"])
        changes = await request.json()
    except ValueError:
        raise web.HTTPBadRequest() from None
    if not 0 < uid < 2**63 or uid == settings.OWNER_ID:
        raise web.HTTPForbidden()
    if not isinstance(changes, dict) or not changes:
        raise web.HTTPBadRequest()
    for key, value in changes.items():
        if key in ("first_name", "last_name", "username"):
            if value is not None and not isinstance(value, str):
                raise web.HTTPBadRequest()
            value = (value or "").strip()
            if key == "username":
                value = value.removeprefix("@")
                if value and not re.fullmatch(r"[a-zA-Z0-9_]{1,64}", value):
                    raise web.HTTPBadRequest()
            if len(value) > 128 or not value.isprintable():
                raise web.HTTPBadRequest()
            changes[key] = value or None
            continue
        if key == "role" and value in ("admin", "user"):
            continue
        if key == "language_code" and value in ("ru", "en"):
            continue
        if key in ("notify_on_edit", "notify_on_delete", "is_blocked") and type(value) is bool:
            continue
        raise web.HTTPBadRequest()
    async with async_session.begin() as session:
        result = await session.execute(update(User).where(
            User.telegram_id == uid, User.role != "owner").values(**changes).returning(User.id))
        if result.scalar_one_or_none() is None:
            raise web.HTTPNotFound()
    return web.Response(status=204)


async def users(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    query = request.query.get("q", "").strip().removeprefix("@")
    try:
        offset = int(request.query.get("offset", "0"))
    except ValueError:
        raise web.HTTPBadRequest() from None
    if not 0 <= offset <= 2**31 - 1 or len(query) > 128 or "\x00" in query:
        raise web.HTTPBadRequest()

    stmt = select(
        User.telegram_id, User.first_name, User.last_name, User.username,
        User.language_code, User.role, User.is_blocked, User.created_at, User.last_activity,
        User.notify_on_delete, User.notify_on_edit, User.updated_at,
        (User.telegram_id == settings.OWNER_ID).label("owner"),
        select(func.count()).select_from(Message).where(
            Message.telegram_id == User.telegram_id).scalar_subquery().label("stored"),
    )
    if query:
        stmt = stmt.where(or_(
            func.concat_ws(" ", User.first_name, User.last_name).icontains(query, autoescape=True),
            User.username.icontains(query, autoescape=True),
            cast(User.telegram_id, String).startswith(query, autoescape=True),
        ))
    filters = {
        "blocked": User.is_blocked, "allowed": ~User.is_blocked,
        "admins": User.role.in_(["owner", "admin"]), "today": User.created_at >= func.current_date(),
    }
    group = request.query.get("filter")
    if group in filters:
        stmt = stmt.where(filters[group])
    sort = {"activity": User.last_activity.desc(), "old": User.id.asc(),
            "name": User.first_name.asc()}.get(request.query.get("sort"), User.id.desc())
    async with async_session() as session:
        total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = await session.execute(stmt.order_by(sort, User.id.desc()).offset(offset).limit(PAGE_SIZE + 1))
        items = [dict(row) for row in rows.mappings()]
    for item in items:
        for field in ("created_at", "last_activity", "updated_at"):
            item[field] = item[field].isoformat()
    return web.json_response(
        {"total": total, "items": items[:PAGE_SIZE], "more": len(items) > PAGE_SIZE},
        headers={"Cache-Control": "no-store"},
    )


async def index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


async def cleanup(app: web.Application) -> None:
    await engine.dispose()


def create_app() -> web.Application:
    app = web.Application()
    app[AVATARS] = AvatarCache()
    app.router.add_get("/api/users/{uid:[0-9]{1,19}}/avatar", avatar)
    app.router.add_get("/", index)
    app.router.add_get("/api/users", users)
    app.router.add_static("/static", STATIC)
    app.router.add_get("/api/stats", stats)
    chats = "/api/users/{uid:[0-9]{1,19}}/chats"
    app.router.add_get(chats, conversations)
    app.router.add_get(chats + "/{peer:-?[0-9]{1,19}}", conversations)
    app.router.add_get(chats + "/{peer:-?[0-9]{1,19}}/{mid:[0-9]{1,10}}/file", attachment)
    app.router.add_patch("/api/users/{uid}", edit_user)
    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    web.run_app(create_app(), host=parser.parse_args().host, port=8080, access_log=None)
