import json
import argparse

import asyncio
import re
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import monotonic, time
from weakref import WeakValueDictionary

from aiohttp import ClientError, web
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.utils.web_app import safe_parse_webapp_init_data
from sqlalchemy import String, case, cast, func, or_, select, update

from ..premium import PLANS
from ..cache import redis
from .visits import last_visit, remember_visit
from .billing import setup_billing
from .broadcast import setup_broadcast
from .mirrors import mirror, mirror_context, setup_mirrors, signed_launch
from .notifications import setup_notifications
from .support import setup_support
from .localization import web_messages
from .messages import LABELS, describe, download_file
from ..commands.parser import valid_prefix
from ..core import settings
from ..database.models import Automation, Mirror, Message, Notification, Payment, Setting, User
from ..database.repositories.setting_repository import SettingRepository
from ..database.session import async_session, engine

STATIC = Path(__file__).with_name("static")
PAGE_SIZE = 30


def verified_launch(raw: str):
    token = settings.BOT_TOKEN.get_secret_value()
    if not token or not raw:
        raise web.HTTPUnauthorized()
    try:
        data = signed_launch(mirror.get().bot_id, raw) if mirror.get() else safe_parse_webapp_init_data(token, raw)
    except (ValueError, TypeError, KeyError, OverflowError):
        raise web.HTTPUnauthorized() from None
    if not -30 <= time() - data.auth_date.timestamp() <= 1800:
        raise web.HTTPUnauthorized()
    if not data.user:
        raise web.HTTPUnauthorized()
    return data


def telegram_user_id(raw: str) -> int:
    return verified_launch(raw).user.id


def authorize(raw: str) -> None:
    if mirror.get() or telegram_user_id(raw) != settings.OWNER_ID:
        raise web.HTTPForbidden()


class AvatarCache:
    def __init__(self):
        self.entries = OrderedDict()
        self.locks = WeakValueDictionary()
        self.slots = asyncio.Semaphore(3)
        self.retry_after = 0

    async def get(self, uid: int) -> bytes | None:
        async with self.locks.setdefault(uid, asyncio.Lock()):
            expires, photo = self.entries.get(uid, (0, None))
            if expires > monotonic():
                self.entries.move_to_end(uid)
                return photo
            try:
                async with self.slots, asyncio.timeout(6):
                    if self.retry_after > monotonic():
                        return None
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
    return await avatar_response(request, uid)


async def avatar_response(request: web.Request, uid: int) -> web.Response:
    photo = await request.app[AVATARS].get(uid)
    return web.Response(status=200 if photo else 204, body=photo, content_type="image/jpeg",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


# Rolling windows use short, equally sized buckets. Other periods use UTC calendar days.
WINDOWS = {"1h": (12, 5), "3h": (12, 15), "6h": (12, 30), "12h": (12, 60), "1": (24, 60)}


def stats_window(days, selected, now):
    if selected:
        try:
            start = datetime.strptime(selected, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            raise web.HTTPBadRequest() from None
        if start > now or start.year < 2013:
            raise web.HTTPBadRequest()
        return start, 24, 60
    if days in WINDOWS:
        count, minutes = WINDOWS[days]
        return now - timedelta(minutes=count * minutes), count, minutes
    if days not in {"3", "7", "14", "30", "90", "180", "365"}:
        raise web.HTTPBadRequest()
    count = int(days)
    return now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=count-1), count, 0


async def stats(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    now = datetime.now(timezone.utc)
    start, count, minutes = stats_window(request.query.get("days", "7"), request.query.get("date"), now)
    step = timedelta(minutes=minutes or 1440)
    end = min(now, start + count * step)
    times = [start + i * step for i in range(count)]
    period = (Message.created_at >= start, Message.created_at < end)
    incoming = Message.recipient_data["telegram_id"].astext == cast(Message.telegram_id, String)
    async with async_session() as session:
        bucket = func.date_bin(step, User.created_at, start)
        registrations = dict((await session.execute(select(bucket, func.count()).where(
            User.created_at >= start, User.created_at < end).group_by(bucket))).all())
        bucket = func.date_bin(step, Message.created_at, start)
        rows = await session.execute(select(bucket, Message.content_type, func.count()).where(
            *period, incoming).group_by(bucket, Message.content_type))
        by_type = {}
        messages = [0] * count
        for instant, kind, n in rows:
            index = (instant - start) // step
            by_type.setdefault(kind, {})[index] = n
            messages[index] += n

        languages = (await session.execute(select(User.language_code, func.count())
                     .group_by(User.language_code).order_by(func.count().desc()))).all()
        activity = select(Message.telegram_id, func.count().label("n")).where(
            *period).group_by(Message.telegram_id).subquery()
        leaders = (await session.execute(
            select(User.telegram_id, User.first_name, User.last_name, User.username,
                   activity.c.n, func.count().over().label("accounts"))
            .join(activity, User.telegram_id == activity.c.telegram_id)
            .order_by(activity.c.n.desc(), User.telegram_id).limit(10)
        )).mappings().all()
        blocked = await session.scalar(select(func.count()).select_from(User).where(User.is_blocked))
        stored = await session.scalar(select(func.count()).select_from(Message))
    return web.json_response(dict(
        start=start.isoformat() if minutes else start.date().isoformat(), minutes=minutes,
        users=[registrations.get(t, 0) for t in times], messages=messages, blocked=blocked,
        total=sum(n for _, n in languages), stored=stored, accounts=leaders[0]["accounts"] if leaders else 0,
        languages=[list(r) for r in languages], by_type=by_type, labels=LABELS,
        leaders=[dict(row) for row in leaders],
    ), headers={"Cache-Control": "no-store"})


async def project_settings(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    async with async_session.begin() as session:
        repo = SettingRepository(session)
        if request.method == "PATCH":
            try:
                payload = await request.json()
            except ValueError:
                raise web.HTTPBadRequest() from None
            if (not isinstance(payload, dict) or set(payload) != {"maintenance_mode"}
                    or type(payload["maintenance_mode"]) is not bool):
                raise web.HTTPBadRequest()
            mode = payload["maintenance_mode"]
            await repo.update_maintenance_mode(mode)
        else:
            current = await repo.get_settings()
            mode = bool(current and current.maintenance_mode)
    return web.json_response({"maintenance_mode": mode}, headers={"Cache-Control": "no-store"})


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
        # Aggregate IDs first. Read the contact JSON only for the latest row of each page.
        latest = func.max(Message.id)
        groups = base.with_only_columns(
            latest.label("id"), func.count().label("count")
        ).group_by(peer_id)
        if before:
            groups = groups.having(latest < before)
        page = groups.order_by(latest.desc()).limit(PAGE_SIZE + 1).subquery()
        stmt = select(Message.id, Message.created_at, peer.label("peer"), page.c.count).join(
            page, Message.id == page.c.id).order_by(Message.id.desc())
    else:
        stmt = base.with_only_columns(
            Message.id, Message.created_at, outgoing.label("outgoing"),
            Message.content_type, Message.message_text,
            Message.message_data, Message.telegram_message_id,
        ).where(peer_id == selected, Message.id < before if before else True).order_by(
            Message.id.desc()).limit(PAGE_SIZE + 1)

    async with async_session() as session:
        rows = (await session.execute(stmt)).mappings().all()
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
    admins = or_(User.role.in_(["owner", "admin"]), User.telegram_id == settings.OWNER_ID)
    if request.query.get("scope") == "team":
        stmt = stmt.where(admins)
    filters = {
        "blocked": User.is_blocked, "allowed": ~User.is_blocked,
        "admins": admins, "today": User.created_at >= func.current_date(),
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


class BotIdentity:
    """Resolve the public bot handle server-side, independently of launch URL parameters."""

    def __init__(self):
        self.lock = asyncio.Lock()
        self.username = None
        self.expires = 0

    async def get(self):
        async with self.lock:
            if monotonic() >= self.expires:
                try:
                    async with asyncio.timeout(4), Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
                        self.username = (await bot.me()).username
                    self.expires = monotonic() + 900
                except (TimeoutError, TelegramAPIError, ClientError, ValueError):
                    self.expires = monotonic() + 30
            return self.username


IDENTITY = web.AppKey("identity", BotIdentity)


async def profile_user(session, uid: int) -> User:
    maintenance = select(Setting.maintenance_mode).limit(1).scalar_subquery()
    row = (await session.execute(select(User, maintenance).where(User.telegram_id == uid))).one_or_none()
    if row is None:
        raise web.HTTPNotFound()
    user, paused = row
    if uid != settings.OWNER_ID:
        if user.is_blocked:
            raise web.HTTPForbidden()
        if paused:
            raise web.HTTPServiceUnavailable()
    return user


async def my_avatar(request: web.Request) -> web.Response:
    uid = telegram_user_id(request.headers.get("X-Telegram-Init-Data", ""))
    async with async_session() as session:
        await profile_user(session, uid)
    return await avatar_response(request, uid)


async def user_visit(request: web.Request) -> web.Response:
    return await last_visit(profile_id(request))


async def user_summary(request: web.Request) -> web.Response:
    uid = profile_id(request)
    outgoing, _, peer_id = participants(uid)
    async with async_session() as session:
        user = (await session.execute(select(
            User.id, User.command_prefix, User.text_modes
        ).where(User.telegram_id == uid))).one_or_none()
        if not user:
            raise web.HTTPNotFound()
        connections = await session.execute(select(
            Automation.bot_id, Mirror.username, Automation.enabled,
            Automation.connected_at, Automation.disconnected_at,
        ).outerjoin(Mirror, Mirror.bot_id == Automation.bot_id)
            .where(Automation.telegram_id == uid).order_by(Automation.updated_at.desc()))
        messages = (await session.execute(select(
            func.count(peer_id.distinct()).label("peers"),
            func.count().filter(outgoing).label("sent"),
            func.count().filter(Message.recipient_data["telegram_id"].astext == str(uid)).label("received"),
            func.min(Message.created_at).label("first_at"),
            func.max(Message.created_at).label("last_at"),
        ).where(Message.telegram_id == uid))).one()
        kinds = await session.execute(select(Message.content_type, func.count()).where(
            Message.telegram_id == uid).group_by(Message.content_type).order_by(func.count().desc()))
        events = await session.execute(select(Notification.kind, func.count()).where(
            Notification.telegram_id == uid).group_by(Notification.kind))
        payments = await session.execute(select(
            Payment.plan, Payment.starts_at, Payment.ends_at, Payment.currency, Payment.amount
        ).where(Payment.telegram_id == uid, Payment.refunded_at.is_(None),
                Payment.starts_at.is_not(None), Payment.ends_at.is_not(None)).order_by(Payment.starts_at))

    now = datetime.now(timezone.utc)
    totals = {}
    plans = []
    for payment in payments:
        totals[payment.currency] = totals.get(payment.currency, 0) + float(payment.amount)
        if payment.ends_at > now:
            plans.append({"name": payment.plan, "active": payment.starts_at <= now,
                          "start": payment.starts_at.isoformat(), "end": payment.ends_at.isoformat()})
    return web.json_response({
        "id": user.id, "prefix": user.command_prefix if valid_prefix(user.command_prefix) else None,
        "modes": user.text_modes,
        "automation": [{
            "main": str(row.bot_id) == settings.BOT_TOKEN.get_secret_value().partition(":")[0],
            "bot_id": row.bot_id, "username": row.username, "enabled": row.enabled,
            "connected_at": row.connected_at.isoformat(),
            "disconnected_at": row.disconnected_at.isoformat() if row.disconnected_at else None,
        } for row in connections],
        "peers": messages.peers, "sent": messages.sent, "received": messages.received,
        "first": messages.first_at.isoformat() if messages.first_at else None,
        "last": messages.last_at.isoformat() if messages.last_at else None,
        "types": [[LABELS.get(kind, kind), count] for kind, count in kinds],
        "events": dict(events.all()), "totals": totals, "plans": plans,
    }, headers={"Cache-Control": "private, no-store"})


async def get_profile(request: web.Request) -> web.Response:
    try:
        return await my_profile(request)
    except web.HTTPNotFound:
        # Only a valid Telegram launch with no matching user needs registration.
        username = mirror.get().username if mirror.get() else await request.app[IDENTITY].get()
        return web.json_response(
            {"registration_required": True, "bot_username": username},
            status=404, headers={"Cache-Control": "private, no-store"},
        )


async def my_profile(request: web.Request) -> web.Response:
    launch = verified_launch(request.headers.get("X-Telegram-Init-Data", ""))
    uid = launch.user.id
    changes = {}
    if request.method == "PATCH":
        try:
            changes = await request.json()
        except ValueError:
            raise web.HTTPBadRequest() from None
        if not isinstance(changes, dict) or not changes:
            raise web.HTTPBadRequest()
        for key, value in changes.items():
            if key == "command_prefix" and (value is None or valid_prefix(value)):
                continue
            if key == "language_code" and value in ("ru", "en"):
                continue
            if key in ("notify_on_delete", "notify_on_edit") and type(value) is bool:
                continue
            raise web.HTTPBadRequest()

    async with async_session.begin() as session:
        user = await profile_user(session, uid)
        for field, value in changes.items():
            setattr(user, field, value)
        result = {key: getattr(user, key) for key in (
            "telegram_id", "first_name", "last_name", "username", "language_code",
            "notify_on_delete", "notify_on_edit", "command_prefix",
        )}
        if not valid_prefix(result["command_prefix"]):
            result["command_prefix"] = None
        result["created_at"] = user.created_at.isoformat()
        result["last_activity"] = user.last_activity.isoformat()
    if request.method == "GET":
        result["bot_username"] = mirror.get().username if mirror.get() else await request.app[IDENTITY].get()
        if mirror.get():
            result["main_bot"] = await request.app[IDENTITY].get()
        await remember_visit(request, uid, launch)
    return web.json_response(result, headers={"Cache-Control": "private, no-store"})


# Keep the sprite in the document so Telegram WebViews need no external SVG references.
WEB_MESSAGES = web_messages()
CHECKOUT = (STATIC / "checkout.html").read_text(encoding="utf-8")
STORE_PAGE = (STATIC / "store.html").read_text(encoding="utf-8").replace(
    "<!-- checkout -->", CHECKOUT).replace("<!-- messages -->", WEB_MESSAGES)
USER_PAGE = (STATIC / "app.html").read_text(encoding="utf-8").replace(
    "<!-- lucide -->", (STATIC / "icons.svg").read_text(encoding="utf-8")
).replace("<!-- checkout -->", CHECKOUT).replace("<!-- messages -->", WEB_MESSAGES).replace("<!-- plans -->", json.dumps({
    name: {"stars": plan["stars"], "days": plan["days"], "rub": plan["rub"]} for name, plan in PLANS.items()
}))


async def user_app(request: web.Request) -> web.Response:
    return web.Response(text=USER_PAGE, content_type="text/html", headers={"Cache-Control": "no-cache"})


async def store_page(request: web.Request) -> web.Response:
    return web.Response(text=STORE_PAGE, content_type="text/html",
                        headers={"X-Frame-Options": "DENY", "Cache-Control": "no-cache"})


async def index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


async def cleanup(app: web.Application) -> None:
    await redis.aclose()
    await engine.dispose()


def create_app(*, support_worker=True) -> web.Application:
    app = web.Application(middlewares=[mirror_context])
    app[AVATARS] = AvatarCache()
    app.router.add_get("/api/users/{uid:[0-9]{1,19}}/avatar", avatar)
    app[IDENTITY] = BotIdentity()
    setup_billing(app, telegram_user_id, profile_user, IDENTITY, authorize)
    setup_broadcast(app, authorize)
    setup_mirrors(app, telegram_user_id, profile_user)
    setup_notifications(app, telegram_user_id, profile_user, avatar_response)
    setup_support(app, telegram_user_id, profile_user, authorize, worker=support_worker)
    app.router.add_get("/premium", store_page)
    app.router.add_get("/", index)
    app.router.add_get("/admin", index)
    app.router.add_get("/app", user_app)
    app.router.add_get("/app/", user_app)
    app.router.add_get("/api/me", get_profile)
    app.router.add_get("/api/me/avatar", my_avatar)
    app.router.add_patch("/api/me", my_profile)
    app.router.add_get("/api/users", users)
    app.router.add_get("/api/users/{uid:[0-9]{1,19}}/visit", user_visit)
    app.router.add_get("/api/users/{uid:[0-9]{1,19}}/summary", user_summary)
    app.router.add_static("/static", STATIC)
    app.router.add_get("/api/stats", stats)
    app.router.add_get("/api/settings", project_settings)
    app.router.add_patch("/api/settings", project_settings)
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
