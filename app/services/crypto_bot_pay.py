import asyncio
import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation, ROUND_UP
from time import monotonic

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from ..core import settings
from ..database.models import Payment
from ..database.session import async_session
from ..premium import activate, find_order


# USDT is the catalogue unit. Each order records the actual asset and exact amount.
ASSETS = ("USDT", "TON", "BTC", "ETH", "USDC", "LTC", "BNB", "TRX")
API = "https://pay.crypt.bot/api/"
ONE = Decimal(1)


def parse_rates(rows):
    usd = {}
    for row in rows:
        if (row.get("is_valid") is not True or row.get("target") != "USD"
                or row.get("source") not in ASSETS):
            continue
        rate = Decimal(str(row["rate"]))
        if rate.is_finite() and rate > 0:
            usd[row["source"]] = rate
    rates = {"USDT": ONE}
    if "USDT" in usd:
        for asset in ASSETS[1:]:
            if asset in usd:
                rates[asset] = usd["USDT"] / usd[asset]
    return rates


class ExchangeRates:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.rates = {"USDT": ONE}
        self.expires = 0

    async def get(self):
        async with self.lock:
            if monotonic() >= self.expires:
                headers = {"Crypto-Pay-API-Token": settings.CRYPTO_PAY_TOKEN.get_secret_value()}
                try:
                    async with ClientSession(timeout=ClientTimeout(total=5)) as client:
                        async with client.get(API + "getExchangeRates", headers=headers,
                                              allow_redirects=False) as response:
                            data = await response.json()
                    self.rates = parse_rates(data["result"]) if data.get("ok") else {"USDT": ONE}
                except (ClientError, TimeoutError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation):
                    self.rates = {"USDT": ONE}
                self.expires = monotonic() + (60 if len(self.rates) > 1 else 15)
            return self.rates


def asset_amount(usdt, rate, asset):
    unit = Decimal("0.000001") if asset in ("TRX", "USDC", "USDT") else Decimal("0.00000001")
    return (Decimal(usdt) * rate).quantize(unit, rounding=ROUND_UP)


def amount_text(amount):
    return format(Decimal(amount).normalize(), "f")


async def crypto_invoice(payment: Payment) -> str:
    headers = {"Crypto-Pay-API-Token": settings.CRYPTO_PAY_TOKEN.get_secret_value()}
    if payment.currency not in ASSETS:
        raise ValueError
    body = {"asset": payment.currency, "amount": amount_text(payment.amount), "payload": payment.reference,
            "description": f"Darkvion {payment.plan} · 30 days", "expires_in": 900}
    async with ClientSession(timeout=ClientTimeout(total=10)) as client:
        async with client.post(API + "createInvoice", json=body,
                               headers=headers, allow_redirects=False) as response:
            data = await response.json()
    if not data.get("ok"):
        raise web.HTTPBadGateway()
    result = data["result"]
    if (result.get("asset") != payment.currency or result.get("payload") != payment.reference
            or Decimal(str(result["amount"])) != payment.amount):
        raise ValueError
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
        if (not payment or payment.currency not in ASSETS or not payment.invoice_id
                or payment.invoice_id != invoice.get("invoice_id")
                or invoice.get("asset") != payment.currency or invoice.get("status") != "paid"
                or not amount.is_finite() or amount != payment.amount):
            raise web.HTTPBadRequest()
        if not payment.charge:
            await activate(session, payment, f"crypto:{payment.invoice_id}")
    return web.Response()
