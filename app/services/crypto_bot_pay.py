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
        if (not isinstance(row, dict) or row.get("is_valid") is not True or row.get("target") != "USD"
                or row.get("source") not in ASSETS):
            continue
        try:
            rate = Decimal(str(row.get("rate")))
        except InvalidOperation:
            continue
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
    if not isinstance(data, dict) or data.get("ok") is not True or not isinstance(data.get("result"), dict):
        raise web.HTTPBadGateway()
    result = data["result"]
    if (result.get("asset") != payment.currency or result.get("payload") != payment.reference
            or Decimal(str(result["amount"])) != payment.amount):
        raise ValueError
    invoice_id = result.get("invoice_id")
    url = result.get("bot_invoice_url")
    if (type(invoice_id) is not int or not 0 < invoice_id < 2**63
            or not isinstance(url, str) or not url.lower().startswith("https://t.me/")):
        raise web.HTTPBadGateway()
    payment.invoice_id = invoice_id
    return url


async def crypto_webhook(request: web.Request) -> web.Response:
    if not settings.CRYPTO_PAY_TOKEN:
        raise web.HTTPNotFound()
    raw = await request.read()
    key = hashlib.sha256(settings.CRYPTO_PAY_TOKEN.get_secret_value().encode()).digest()
    signature = hmac.new(key, raw, hashlib.sha256).hexdigest()
    supplied = request.headers.get("crypto-pay-api-signature", "")
    if not supplied.isascii() or not hmac.compare_digest(signature, supplied):
        raise web.HTTPForbidden()
    try:
        update = json.loads(raw)
        if update["update_type"] != "invoice_paid":
            return web.Response()
        invoice = update["payload"]
        amount = Decimal(str(invoice["amount"]))
        reference = invoice["payload"]
        invoice_id = invoice["invoice_id"]
        if (not isinstance(reference, str) or not reference.isascii() or not reference.isprintable()
                or not 0 < len(reference) <= 48 or type(invoice_id) is not int or not 0 < invoice_id < 2**63):
            raise ValueError
    except (ValueError, KeyError, TypeError, InvalidOperation):
        raise web.HTTPBadRequest() from None
    async with async_session.begin() as session:
        payment = await find_order(session, reference)
        if (not payment or payment.currency not in ASSETS
                or invoice.get("asset") != payment.currency or invoice.get("status") != "paid"
                or not amount.is_finite() or amount != payment.amount):
            raise web.HTTPBadRequest()
        # A paid webhook can race the transaction that records the provider's ID.
        if payment.invoice_id is None:
            raise web.HTTPServiceUnavailable(headers={"Retry-After": "5"})
        if payment.invoice_id != invoice_id:
            raise web.HTTPBadRequest()
        if not payment.charge:
            await activate(session, payment, f"crypto:{payment.invoice_id}")
    return web.Response()
