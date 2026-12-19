import argparse
from datetime import timedelta
from pathlib import Path
from time import time

from aiohttp import web
from aiogram.utils.web_app import safe_parse_webapp_init_data
from sqlalchemy import String, cast, func, or_, select, update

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


async def stats(request: web.Request) -> web.Response:
    authorize(request.headers.get("X-Telegram-Init-Data", ""))
    days = request.query.get("days", "7")
    if days not in {"3", "7", "14", "30", "365"}:
        raise web.HTTPBadRequest()
    async with async_session() as session:
        today = await session.scalar(select(func.current_date()))
        start = today - timedelta(days=int(days) - 1)
        series = []
        for model in (User, Message):
            day = func.date(model.created_at)
            result = await session.execute(select(day, func.count()).where(
                model.created_at >= start).group_by(day))
            counts = dict(result.all())
            series.append([counts.get(start + timedelta(days=i), 0) for i in range(int(days))])

        async def groups(column, *criteria):
            result = await session.execute(select(column, func.count()).where(
                *criteria).group_by(column).order_by(func.count().desc()))
            return result.all()

        languages = await groups(User.language_code)
        types = await groups(Message.content_type, Message.created_at >= start)
        leaders = (await session.execute(
            select(Message.telegram_id, func.count(), func.count().over())
            .where(Message.created_at >= start).group_by(Message.telegram_id)
            .order_by(func.count().desc(), Message.telegram_id).limit(10)
        )).all()
        blocked = await session.scalar(select(func.count()).select_from(User).where(User.is_blocked))
        messages = await session.scalar(select(func.count()).select_from(Message))
    return web.json_response(dict(
        start=start.isoformat(), users=series[0], messages=series[1], blocked=blocked,
        total=sum(n for _, n in languages), stored=messages, accounts=leaders[0][2] if leaders else 0,
        languages=[list(r) for r in languages], types=[list(r) for r in types],
        leaders=[[uid, n] for uid, n, _ in leaders],
    ), headers={"Cache-Control": "no-store"})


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
    app.router.add_get("/", index)
    app.router.add_get("/api/users", users)
    app.router.add_static("/static", STATIC)
    app.router.add_get("/api/stats", stats)
    app.router.add_patch("/api/users/{uid}", edit_user)
    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    web.run_app(create_app(), host=parser.parse_args().host, port=8080, access_log=None)
