import asyncio
import logging
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from functools import partial
from urllib.parse import urljoin, urlsplit
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from aiogram.utils.token import TokenValidationError
from aiohttp import ClientError, web
from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError

from ..core import settings
from ..database.models import SupportMessage, SupportReply, User
from ..database.session import async_session
from . import support_files
from .localization import panel_fluent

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


async def message_input(request):
    if request.content_type == "multipart/form-data":
        data, files = await support_files.multipart_message(request)
    else:
        data, files = await json_object(request, {"body", "client_id"}), []
    body = data.get("body", "")
    if not isinstance(body, str) or len(body := body.strip()) > MAX_BODY or (not files and not body):
        raise web.HTTPBadRequest()
    if "\x00" in body:
        raise web.HTTPBadRequest()
    try:
        body.encode("utf-8")
        client_id = UUID(data["client_id"])
    except (TypeError, ValueError, AttributeError):
        raise web.HTTPBadRequest() from None
    return body, client_id, files


def ticket_id(request):
    value = int(request.match_info["item"])
    if not 0 < value <= 2147483647:
        raise web.HTTPNotFound()
    return value


def author_name(user):
    if not user:
        return ""
    return " ".join(filter(None, (user.first_name, user.last_name)))


def reply_item(row):
    return {"id": row.id, "body": row.body, "from_admin": row.from_admin,
            "created_at": row.created_at.isoformat()}


def list_query(request, scope):
    before = request.query.get("before")
    if before is not None:
        if not (before.isascii() and before.isdecimal() and 0 < len(before) <= 10
                and 0 < int(before) <= 2147483647):
            raise web.HTTPBadRequest()
        scope = scope.where(SupportMessage.id < int(before))
    return scope.order_by(SupportMessage.id.desc()).limit(PAGE_SIZE + 1)


async def items_response(session, request, scope, *, admin=False):
    # One latest reply per ticket, including old requests without any replies.
    last = select(SupportReply.id).where(SupportReply.ticket_id == SupportMessage.id).order_by(
        SupportReply.id.desc()).limit(1).correlate(SupportMessage).scalar_subquery()
    scope = scope.add_columns(SupportReply).outerjoin(SupportReply, SupportReply.id == last)
    if admin:
        scope = scope.add_columns(User).outerjoin(User, User.telegram_id == SupportMessage.telegram_id)
    rows = (await session.execute(list_query(request, scope))).all()
    items = []
    for row in rows[:PAGE_SIZE]:
        item = support_item(row[0], admin=admin)
        if row[1]:
            item["latest"] = reply_item(row[1])
        if admin:
            item["name"] = author_name(row[2])
        items.append(item)
    return web.json_response(
        {"items": items, "next": items[-1]["id"] if len(rows) > PAGE_SIZE else None}, headers=PRIVATE,
    )


def setup_support(app, telegram_user_id, profile_user, authorize, *, worker=True):
    async def own_messages(request):
        uid = telegram_user_id(request.headers.get(AUTH, ""))
        async with async_session() as session:
            await profile_user(session, uid)
            scope = select(SupportMessage).where(SupportMessage.telegram_id == uid)
            return await items_response(session, request, scope)

    async def submit(request):
        uid = telegram_user_id(request.headers.get(AUTH, ""))
        body, client_id, files = await message_input(request)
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
                item = support_item(row)
                item["files"] = await support_files.repeated_files(session, row.id, None, files)
                return web.json_response(item, headers=PRIVATE)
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
            item["files"] = await support_files.save_files(session, row.id, None, uid, files)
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
            return await items_response(session, request, scope, admin=True)

    async def conversation(request, *, admin):
        raw = request.headers.get(AUTH, "")
        if admin:
            authorize(raw)
            uid = None
        else:
            uid = telegram_user_id(raw)
        item_id = ticket_id(request)
        if "file" in request.match_info:
            file_id = int(request.match_info["file"])
            if not 0 < file_id <= 2147483647:
                raise web.HTTPNotFound()
            async with async_session() as session:
                if not admin:
                    await profile_user(session, uid)
                return await support_files.download(session, item_id, file_id, uid)
        writing = request.method == "POST"
        if writing:
            body, client_id, files = await message_input(request)
        async with async_session.begin() as session:
            query = select(SupportMessage).where(SupportMessage.id == item_id)
            if not admin:
                if writing and files:
                    await session.scalar(select(User.id).where(User.telegram_id == uid).with_for_update())
                await profile_user(session, uid)
                query = query.where(SupportMessage.telegram_id == uid)
            # Closing and replying take the same row lock, including across panel replicas.
            ticket = await session.scalar(query.with_for_update() if writing else query)
            if ticket is None:
                raise web.HTTPNotFound()
            replies = select(SupportReply).where(SupportReply.ticket_id == item_id)
            if writing:
                existing = await session.scalar(replies.where(
                    SupportReply.from_admin == admin, SupportReply.client_id == client_id))
                if existing:
                    if existing.body != body:
                        raise web.HTTPConflict()
                    item = reply_item(existing)
                    item["files"] = await support_files.repeated_files(session, item_id, existing.id, files)
                    return web.json_response(item, headers=PRIVATE)
                if ticket.closed_at:
                    raise web.HTTPConflict()
                if not admin:
                    recent = await session.scalar(select(func.count()).select_from(SupportReply).where(
                        SupportReply.ticket_id == item_id, ~SupportReply.from_admin,
                        SupportReply.created_at >= now() - timedelta(minutes=1)))
                    if recent >= 15:
                        raise web.HTTPTooManyRequests(headers={"Retry-After": "60"})
                reply = SupportReply(ticket_id=item_id, from_admin=admin, client_id=client_id, body=body)
                session.add(reply)
                await session.flush()
                item = reply_item(reply)
                item["files"] = await support_files.save_files(session, item_id, reply.id, uid, files)
                return web.json_response(item, status=201, headers=PRIVATE)

            cursor = request.query.get("after", "0")
            if not cursor.isascii() or not cursor.isdecimal() or len(cursor) > 10 or int(cursor) > 2147483647:
                raise web.HTTPBadRequest()
            rows = (await session.scalars(replies.where(SupportReply.id > int(cursor))
                    .order_by(SupportReply.id).limit(PAGE_SIZE + 1))).all()
            result = {
                "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
                "messages": [reply_item(row) for row in rows[:PAGE_SIZE]],
                "more": len(rows) > PAGE_SIZE,
            }
            if "after" not in request.query:
                result["ticket"] = support_item(ticket, admin=admin)
                if admin:
                    user = await session.scalar(select(User).where(User.telegram_id == ticket.telegram_id))
                    result["ticket"].update(name=author_name(user), username=user.username if user else None)
            await support_files.add_files(session, item_id, result)
            return web.json_response(result, headers=PRIVATE)

    async def close_ticket(request):
        authorize(request.headers.get(AUTH, ""))
        item_id = ticket_id(request)
        data = await json_object(request, {"status"})
        if data["status"] != "closed":
            raise web.HTTPBadRequest()
        async with async_session.begin() as session:
            row = await session.get(SupportMessage, item_id, with_for_update=True)
            if row is None:
                raise web.HTTPNotFound()
            row.closed_at = row.closed_at or now()
            item = support_item(row, admin=True)
        return web.json_response(item, headers=PRIVATE)

    app.router.add_get("/api/me/support", own_messages)
    app.router.add_post("/api/me/support", submit)
    app.router.add_get("/api/admin/support", admin_messages)
    suffix = r"/{item:[0-9]{1,10}}"
    for role in ("me", "admin"):
        path = f"/api/{role}/support" + suffix
        handler = partial(conversation, admin=role == "admin")
        app.router.add_get(path, handler)
        app.router.add_post(path, handler)
        app.router.add_get(path + r"/files/{file:[0-9]{1,10}}", handler)
    app.router.add_patch("/api/admin/support" + suffix, close_ticket)
    if worker:
        app.cleanup_ctx.append(notification_context)


def notification_keyboard(path, label):
    try:
        url = urlsplit(settings.ADMIN_WEBAPP_URL)
    except ValueError:
        return None
    if url.scheme != "https" or not url.netloc:
        return None
    link = urljoin(settings.ADMIN_WEBAPP_URL, path)
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=label, web_app=WebAppInfo(url=link)),
    ]])


def pending_notice(model):
    return select(model).where(
        model.notified_at.is_(None), model.notification_attempts < MAX_ATTEMPTS,
        model.next_notification_at <= now(),
    ).order_by(model.next_notification_at, model.id).limit(1).with_for_update(skip_locked=True)


async def notify_one(bot, *, replies_first=False):
    models = (SupportReply, SupportMessage) if replies_first else (SupportMessage, SupportReply)
    async with async_session.begin() as session:
        for model in models:
            row = await session.scalar(pending_notice(model))
            if row is not None:
                break
        else:
            return False
        ticket = row if model is SupportMessage else await session.get(SupportMessage, row.ticket_id)
        user = await session.scalar(select(User).where(User.telegram_id == ticket.telegram_id))
        if isinstance(row, SupportReply) and row.from_admin:
            recipient = ticket.telegram_id
            lang = "en" if user and user.language_code == "en" else "ru"
            text = panel_fluent().get("support-answered", lang, ticket=str(ticket.id))
            keyboard = notification_keyboard(f"/app?view=support/{ticket.id}",
                                             panel_fluent().get("support-read", lang))
        else:
            recipient = settings.OWNER_ID
            title = "Новое обращение" if row is ticket else "Новое сообщение в обращении"
            name = author_name(user) or "Пользователь"
            handle = f" (@{user.username})" if user and user.username else ""
            text = f"{title} Darkvion №{ticket.id}\n{name}{handle}\nTelegram ID: {ticket.telegram_id}"
            keyboard = notification_keyboard(f"/admin?view=support&ticket={ticket.id}", "Открыть чат")
        # Reserve the attempt before network I/O. A crashed worker leaves a scheduled retry.
        row.notification_attempts += 1
        delay = 15 * 2 ** (row.notification_attempts - 1)
        row.next_notification_at = now() + timedelta(seconds=delay)

    try:
        async with asyncio.timeout(5):
            await bot.send_message(recipient, text, reply_markup=keyboard, parse_mode=None)
    except TelegramRetryAfter as exc:
        changes = {"next_notification_at": now() + timedelta(seconds=max(delay, exc.retry_after))}
    except (TelegramAPIError, ClientError, TimeoutError, OSError):
        changes = {}
    else:
        changes = {"notified_at": now()}

    if changes:
        async with async_session.begin() as session:
            await session.execute(update(model).where(
                model.id == row.id, model.notification_attempts == row.notification_attempts,
                model.notified_at.is_(None),
            ).values(**changes))
    if "notified_at" not in changes and row.notification_attempts >= MAX_ATTEMPTS:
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
        replies_first = False
        while True:
            try:
                pending = await notify_one(bot, replies_first=replies_first)
                if pending:
                    replies_first = not replies_first
            except (SQLAlchemyError, OSError, TimeoutError):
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
