import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation

from aiohttp import ClientSession, ClientTimeout, web

from ..core import settings
from ..database.models import Payment
from ..database.session import async_session
from ..premium import activate, find_order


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
