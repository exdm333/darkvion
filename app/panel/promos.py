import re
from collections import OrderedDict
from time import monotonic
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from secrets import token_urlsafe

from aiohttp import web
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from ..core import settings
from ..services.payment_methods import get_method
from ..database.models import Payment, Promo
from ..database.session import async_session
from ..premium import PLANS, activate

PRIVATE = {"Cache-Control": "private, no-store"}


attempts = OrderedDict()


def limit_attempts(uid):
    now = monotonic()
    start, count = attempts.pop(uid, (now, 0))
    if now - start >= 60:
        start, count = now, 0
    attempts[uid] = (start, count + 1)
    if len(attempts) > 10000:
        attempts.popitem(last=False)
    if count >= 20:
        raise web.HTTPTooManyRequests()


def code_of(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{4,32}", value.strip()):
        raise web.HTTPBadRequest()
    return value.strip().upper()


def number(data, key, limit):
    value = data.get(key)
    if type(value) is not int or not 1 <= value <= limit:
        raise web.HTTPBadRequest()
    return value


def new_promo(data):
    item = Promo(code=code_of(data.get("code")), uses=number(data, "uses", 1000000),
                 expires_at=datetime.now(timezone.utc) + timedelta(days=number(data, "valid", 3650)))
    if data.get("kind") == "discount":
        item.percent = number(data, "percent", 99)
    elif data.get("kind") == "gift" and data.get("plan") in tuple(PLANS):
        item.plan, item.days = data["plan"], number(data, "days", 3650)
    else:
        raise web.HTTPBadRequest()
    return item


def occupied():
    # Pending invoices reserve a slot beyond the 15 minute checkout window.
    return or_(Payment.charge.is_not(None), Payment.reserved_at > datetime.now(timezone.utc) - timedelta(hours=1),
               Payment.created_at > datetime.now(timezone.utc) - timedelta(minutes=20))


async def available(session, uid, code):
    limit_attempts(uid)
    promo = await session.scalar(select(Promo).where(
        Promo.code == code_of(code), Promo.enabled, Promo.expires_at > func.now()
    ).with_for_update())
    if not promo:
        raise web.HTTPUnprocessableEntity()
    total, mine = (await session.execute(select(
        func.count(), func.count().filter(Payment.telegram_id == uid)
    ).where(Payment.promo_id == promo.id, occupied()))).one()
    if mine or total >= promo.uses:
        raise web.HTTPUnprocessableEntity()
    return promo


def discounted(amount, percent, crypto):
    scaled = amount * (100 - percent)
    return Decimal(scaled) / 100 if crypto else max(1, (scaled + 50) // 100)


async def json_object(request):
    try:
        data = await request.json()
    except ValueError:
        raise web.HTTPBadRequest() from None
    if not isinstance(data, dict):
        raise web.HTTPBadRequest()
    return data


def setup_promos(app, authorize, telegram_user_id, profile_user, login_id, prices):
    async def manage(request):
        authorize(request.headers.get("X-Telegram-Init-Data", ""))
        async with async_session.begin() as session:
            if request.method == "POST":
                session.add(new_promo(await json_object(request)))
                try:
                    await session.flush()
                except IntegrityError:
                    raise web.HTTPConflict() from None
            if request.method == "PATCH":
                data = await json_object(request)
                if type(data.get("enabled")) is not bool:
                    raise web.HTTPBadRequest()
                await session.execute(update(Promo).where(
                    Promo.code == code_of(data.get("code"))).values(enabled=data["enabled"]))
            rows = await session.execute(select(Promo, func.count(Payment.id),
                func.count(Payment.charge)).outerjoin(
                    Payment, (Payment.promo_id == Promo.id) & occupied()
                ).group_by(Promo.id).order_by(Promo.id.desc()))
            return web.json_response([dict(code=p.code, plan=p.plan, days=p.days, percent=p.percent,
                uses=p.uses, used=used, pending=total-used, enabled=p.enabled,
                expires=p.expires_at.isoformat()) for p, total, used in rows], headers=PRIVATE)

    async def redeem(request):
        store = request.path == "/api/store/promo"
        if store and not settings.CRYPTO_PAY_TOKEN:
            raise web.HTTPNotFound()
        data = await json_object(request)
        uid = login_id(data) if store else telegram_user_id(request.headers.get("X-Telegram-Init-Data", ""))
        async with async_session.begin() as session:
            await profile_user(session, uid)
            promo = await available(session, uid, request.headers.get("X-Promo-Code"))
            result = dict(code=promo.code, percent=promo.percent, plan=promo.plan, days=promo.days)
            if promo.plan:
                if store:
                    raise web.HTTPUnprocessableEntity()
                if data.get("activate") is True:
                    payment = Payment(telegram_id=uid, plan=promo.plan, currency="PROMO", amount=0,
                                      promo_id=promo.id, reference=token_urlsafe(24))
                    await activate(session, payment, "promo:" + payment.reference, timedelta(days=promo.days))
                    session.add(payment)
                    result.update(start=payment.starts_at.isoformat(), end=payment.ends_at.isoformat())
            if store:
                method = await get_method(session, "usdt")
                if not method["enabled"]:
                    raise web.HTTPConflict()
        if store:
            result["quotes"] = await prices(method, result["percent"])
        return web.json_response(result, headers=PRIVATE)

    app.router.add_get("/api/promos", manage)
    app.router.add_post("/api/promos", manage)
    app.router.add_patch("/api/promos", manage)
    app.router.add_post("/api/me/promo", redeem)
    app.router.add_post("/api/store/promo", redeem)
