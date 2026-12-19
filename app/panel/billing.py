import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from time import time

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import LabeledPrice
from aiogram.utils.auth_widget import check_integrity
from aiohttp import ClientError, ClientSession, ClientTimeout, web
from sqlalchemy import func, select

from ..core import settings
from ..database.models import Message, Payment, User
from ..database.session import async_session
from ..premium import PLANS, activate, find_order, order, subscriptions


def login_id(data: dict) -> int:
    if (not isinstance(data, dict) or not {"id", "hash", "auth_date"} <= data.keys()
            or data.keys() - {"id", "first_name", "last_name", "username", "photo_url", "auth_date", "hash"}
            or type(data["id"]) is not int or type(data["auth_date"]) is not int
            or not -30 <= time() - data["auth_date"] <= 900
            or not check_integrity(settings.BOT_TOKEN.get_secret_value(), data)):
        raise web.HTTPUnauthorized()
    return data["id"]


async def crypto_invoice(payment: Payment) -> str:
    headers = {"Crypto-Pay-API-Token": settings.CRYPTO_PAY_TOKEN.get_secret_value()}
    body = {"asset": "USDT", "amount": str(payment.amount), "payload": payment.reference,
            "description": f"Darkvion {payment.plan} · 30 days", "expires_in": 900}
    async with ClientSession(timeout=ClientTimeout(total=10)) as client:
        async with client.post("https://pay.crypt.bot/api/createInvoice", json=body,
                               headers=headers, allow_redirects=False) as response:
            data = await response.json()
    if not data.get("ok"):
        raise web.HTTPBadGateway()
    result = data["result"]
    payment.invoice_id = int(result["invoice_id"])
    url = result["bot_invoice_url"]
    if not url.lower().startswith("https://t.me/"):
        raise web.HTTPBadGateway()
    return url


async def stars_invoice(payment: Payment) -> str:
    title = f"Darkvion {payment.plan}"
    async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
        return await bot.create_invoice_link(
            title=title, description="Premium · 30 дней / 30 days",
            payload=payment.reference, currency="XTR", provider_token="",
            prices=[LabeledPrice(label=title, amount=payment.amount)],
        )


async def crypto_webhook(request: web.Request) -> web.Response:
    if not settings.CRYPTO_PAY_TOKEN:
        raise web.HTTPNotFound()
    raw = await request.read()
    key = hashlib.sha256(settings.CRYPTO_PAY_TOKEN.get_secret_value().encode()).digest()
    signature = hmac.new(key, raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, request.headers.get("crypto-pay-api-signature", "")):
        raise web.HTTPForbidden()
    try:
        update = json.loads(raw)
        if update["update_type"] != "invoice_paid":
            return web.Response()
        invoice = update["payload"]
        amount = Decimal(str(invoice["amount"]))
        reference = invoice["payload"]
    except (ValueError, KeyError, TypeError, InvalidOperation):
        raise web.HTTPBadRequest() from None
    async with async_session.begin() as session:
        payment = await find_order(session, reference)
        if (not payment or payment.currency != "USDT" or not payment.invoice_id
                or payment.invoice_id != invoice.get("invoice_id")
                or invoice.get("asset") != "USDT" or invoice.get("status") != "paid"
                or amount != payment.amount):
            raise web.HTTPBadRequest()
        if not payment.charge:
            await activate(session, payment, f"crypto:{payment.invoice_id}")
    return web.Response()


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


def setup_billing(app, telegram_user_id, profile_user, identity):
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
        else:
            uid = telegram_user_id(request.headers.get("X-Telegram-Init-Data", ""))
        payment = order(uid, plan, "USDT" if crypto else "XTR")
        async with async_session.begin() as session:
            await profile_user(session, uid)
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
        except (ClientError, TelegramAPIError, TimeoutError, ValueError, KeyError):
            raise web.HTTPBadGateway() from None
        if crypto:
            async with async_session.begin() as session:
                stored = await find_order(session, payment.reference)
                stored.invoice_id = payment.invoice_id
        return web.json_response({"url": url}, headers={"Cache-Control": "no-store"})

    async def store(request):
        if not settings.CRYPTO_PAY_TOKEN:
            raise web.HTTPNotFound()
        username = await request.app[identity].get()
        if not username:
            raise web.HTTPServiceUnavailable()
        return web.json_response({"username": username, "plans": PLANS})

    app.router.add_get("/api/me/premium", premium)
    app.router.add_get("/api/me/premium/report", premium)
    app.router.add_post("/api/me/premium/{plan}", invoice)
    app.router.add_get("/api/store", store)
    app.router.add_post("/api/store/{plan}", invoice)
    app.router.add_post("/api/crypto/webhook", crypto_webhook)
