import re
from datetime import datetime, timedelta, timezone
from time import time
from decimal import Decimal, InvalidOperation

from aiogram.exceptions import TelegramAPIError
from aiogram.utils.auth_widget import check_integrity
from aiohttp import ClientError, web
from sqlalchemy import func, select

from ..core import settings
from ..database.models import Message, Payment, User
from ..database.session import async_session
from .promos import available, discounted, setup_promos
from ..premium import PLANS, find_order, order, subscriptions
from ..services.crypto_bot_pay import ASSETS, ExchangeRates, amount_text, asset_amount, crypto_invoice, crypto_webhook
from ..services.telegram_stars_pay import stars_invoice
from ..services.payment_methods import PROVIDERS, get_method, save_method


def login_id(data: dict) -> int:
    now = time()
    if (not isinstance(data, dict) or not {"id", "hash", "auth_date"} <= data.keys()
            or data.keys() - {"id", "first_name", "last_name", "username", "photo_url", "auth_date", "hash"}
            or type(data["id"]) is not int or not 0 < data["id"] < 2**63
            or type(data["auth_date"]) is not int or not now - 900 <= data["auth_date"] <= now + 30
            or any(not isinstance(value, str) for key, value in data.items() if key not in {"id", "auth_date"})):
        raise web.HTTPUnauthorized()
    try:
        if not check_integrity(settings.BOT_TOKEN.get_secret_value(), data):
            raise web.HTTPUnauthorized()
    except UnicodeError:
        raise web.HTTPUnauthorized() from None
    return data["id"]


async def report(session, uid: int, plan: str) -> dict:
    days = PLANS[plan]["days"]
    day = func.date(func.timezone("UTC", Message.created_at))
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    filters = (Message.telegram_id == uid, Message.created_at >= start - timedelta(days=days - 1))
    rows = await session.execute(select(day, func.count()).where(*filters).group_by(day).order_by(day))
    result = {"daily": [[d.isoformat(), n] for d, n in rows]}
    if plan == "Ultra":
        hour = func.extract("hour", func.timezone("UTC", Message.created_at))
        counts = dict((await session.execute(select(hour, func.count()).where(*filters).group_by(hour))).all())
        result["hourly"] = [counts.get(i, 0) for i in range(24)]
    return result


def setup_billing(app, telegram_user_id, profile_user, identity, authorize):
    rates = ExchangeRates()

    async def prices(method, percent=0):
        return {asset: {name: amount_text(asset_amount(discounted(base, percent, True), rate, asset))
                        for name, base in method["prices"].items()}
                for asset, rate in (await rates.get()).items()}

    setup_promos(app, authorize, telegram_user_id, profile_user, login_id, prices)

    async def manage(request):
        authorize(request.headers.get("X-Telegram-Init-Data", ""))
        async with async_session.begin() as session:
            if request.method == "PUT":
                try:
                    data = await request.json()
                    if not isinstance(data, dict) or data.keys() != PROVIDERS.keys():
                        raise ValueError
                    for provider in PROVIDERS:
                        await save_method(session, provider, data[provider])
                except ValueError:
                    raise web.HTTPBadRequest() from None
            options = {key: await get_method(session, key) for key in PROVIDERS}
        return web.json_response({"methods": options, "crypto_ready": bool(settings.CRYPTO_PAY_TOKEN)},
                                 headers={"Cache-Control": "no-store"})

    async def stars(request):
        async with async_session() as session:
            method = await get_method(session, "stars")
        return web.json_response(method, headers={"Cache-Control": "no-store"})

    async def premium(request):
        uid = telegram_user_id(request.headers.get("X-Telegram-Init-Data", ""))
        async with async_session() as session:
            await profile_user(session, uid)
            periods = await subscriptions(session, uid)
            if request.path.endswith("/report"):
                if not periods or periods[0].starts_at > datetime.now(timezone.utc):
                    raise web.HTTPForbidden()
                data = await report(session, uid, periods[0].plan)
            else:
                data = [{"plan": p.plan, "start": p.starts_at.isoformat(),
                         "end": p.ends_at.isoformat()} for p in periods]
        return web.json_response(data, headers={"Cache-Control": "no-store"})

    async def invoice(request):
        plan = request.match_info["plan"]
        if plan not in PLANS:
            raise web.HTTPNotFound()
        crypto = request.path.startswith("/api/store/")
        if crypto:
            if not settings.CRYPTO_PAY_TOKEN:
                raise web.HTTPServiceUnavailable()
            try:
                uid = login_id(await request.json())
            except ValueError:
                raise web.HTTPBadRequest() from None
            asset = request.headers.get("X-Crypto-Asset", "USDT")
            if asset not in ASSETS:
                raise web.HTTPBadRequest()
            rate = Decimal(1) if asset == "USDT" else (await rates.get()).get(asset)
            if rate is None:
                raise web.HTTPConflict()
        else:
            uid = telegram_user_id(request.headers.get("X-Telegram-Init-Data", ""))
        payment = order(uid, plan, "USDT" if crypto else "XTR")
        async with async_session.begin() as session:
            await profile_user(session, uid)
            method = await get_method(session, "usdt" if crypto else "stars")
            payment.amount = method["prices"][plan]
            if code := request.headers.get("X-Promo-Code"):
                promo = await available(session, uid, code)
                if not promo.percent:
                    raise web.HTTPUnprocessableEntity()
                payment.promo_id = promo.id
                payment.amount = discounted(payment.amount, promo.percent, crypto)
            if crypto:
                payment.currency = asset
                payment.amount = asset_amount(payment.amount, rate, asset)
            expected = request.headers.get("X-Expected-Amount", "")
            # Accept legacy 2-decimal USDT strings without trusting client prices.
            if (not method["enabled"] or not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,8})?", expected)
                    or Decimal(expected) != payment.amount):
                raise web.HTTPConflict()
            # Bound unpaid invoice creation per signed-in account across providers.
            await session.scalar(select(User.id).where(User.telegram_id == uid).with_for_update())
            recent = await session.scalar(select(func.count()).select_from(Payment).where(
                Payment.telegram_id == uid,
                Payment.created_at > datetime.now(timezone.utc) - timedelta(minutes=1)))
            if recent >= 6:
                raise web.HTTPTooManyRequests()
            session.add(payment)
        try:
            url = await (crypto_invoice(payment) if crypto else stars_invoice(payment))
        except (ClientError, TelegramAPIError, TimeoutError, ValueError, KeyError, InvalidOperation):
            raise web.HTTPBadGateway() from None
        if crypto:
            async with async_session.begin() as session:
                stored = await find_order(session, payment.reference)
                stored.invoice_id = payment.invoice_id
        return web.json_response({"url": url}, headers={"Cache-Control": "no-store"})

    async def store(request):
        if not settings.CRYPTO_PAY_TOKEN:
            raise web.HTTPNotFound()
        async with async_session() as session:
            method = await get_method(session, "usdt")
        if not method["enabled"]:
            raise web.HTTPNotFound()
        username = await request.app[identity].get()
        if not username:
            raise web.HTTPServiceUnavailable()
        plans = {name: {"usdt": method["prices"][name]} for name in PLANS}
        return web.json_response({"username": username, "plans": plans, "method": method,
                                  "quotes": await prices(method)},
                                 headers={"Cache-Control": "no-store"})

    app.router.add_get("/api/payment-methods", manage)
    app.router.add_put("/api/payment-methods", manage)
    app.router.add_get("/api/stars", stars)

    app.router.add_get("/api/me/premium", premium)
    app.router.add_get("/api/me/premium/report", premium)
    app.router.add_post("/api/me/premium/{plan}", invoice)
    app.router.add_get("/api/store", store)
    app.router.add_post("/api/store/{plan}", invoice)
    app.router.add_post("/api/crypto/webhook", crypto_webhook)
