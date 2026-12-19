import argparse
from pathlib import Path
from time import time

from aiohttp import web
from aiogram.utils.web_app import safe_parse_webapp_init_data
from sqlalchemy import String, cast, func, or_, select

from ..core import settings
from ..database.models import User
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
    )
    if query:
        stmt = stmt.where(or_(
            func.concat_ws(" ", User.first_name, User.last_name).icontains(query, autoescape=True),
            User.username.icontains(query, autoescape=True),
            cast(User.telegram_id, String).startswith(query, autoescape=True),
        ))
    async with async_session() as session:
        total, today = (await session.execute(select(
            func.count(), func.count().filter(User.created_at >= func.current_date())
        ).select_from(User))).one()
        rows = await session.execute(stmt.order_by(User.id.desc()).offset(offset).limit(PAGE_SIZE + 1))
        items = [dict(row) for row in rows.mappings()]
    for item in items:
        for field in ("created_at", "last_activity"):
            item[field] = item[field].isoformat()
    return web.json_response(
        {"total": total, "today": today, "items": items[:PAGE_SIZE], "more": len(items) > PAGE_SIZE},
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
    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    web.run_app(create_app(), host=parser.parse_args().host, port=8080, access_log=None)
