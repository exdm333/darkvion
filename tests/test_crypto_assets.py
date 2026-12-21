import hashlib
import hmac
import json
import unittest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp.test_utils import TestClient, TestServer
from pydantic import Secret

from app.panel.__main__ import create_app
from app.premium import order
from app.services.crypto_bot_pay import amount_text, asset_amount, parse_rates, crypto_invoice


class CryptoAssets(unittest.IsolatedAsyncioTestCase):
    def test_cross_rates_and_precision(self):
        rows = [dict(is_valid=True, source=name, target="USD", rate=value)
                for name, value in (("USDT", "0.995"), ("TON", "2.5"), ("BTC", "99000"),
                                    ("ETH", "0"), ("TRX", "NaN"), ("OTHER", "1"))]
        rows.append(dict(is_valid=False, source="LTC", target="USD", rate="77"))
        rows.extend([None, dict(is_valid=True, source="BNB", target="USD", rate="missing")])
        rates = parse_rates(rows)
        self.assertEqual(set(rates), {"USDT", "TON", "BTC"})
        self.assertEqual(parse_rates(rows[1:]), {"USDT": 1})
        self.assertEqual(asset_amount(2, rates["TON"], "TON"), Decimal("0.796"))
        self.assertEqual(amount_text(asset_amount(2, rates["BTC"], "BTC")), "0.00002011")
        self.assertEqual(amount_text(Decimal("0.00000001")), "0.00000001")

    @patch("app.services.crypto_bot_pay.settings", CRYPTO_PAY_TOKEN=Secret("example"))
    @patch("app.services.crypto_bot_pay.ClientSession")
    async def test_invoice_uses_selected_asset(self, factory, settings):
        payment = order(42, "Plus", "USDT")
        payment.amount, payment.currency = Decimal("0.00002011"), "BTC"
        result = dict(asset="BTC", amount="0.00002011", invoice_id=92,
                      bot_invoice_url="https://t.me/test", payload=payment.reference)
        post = factory.return_value.__aenter__.return_value.post = MagicMock()
        post.return_value.__aenter__.return_value.json = AsyncMock(return_value=dict(ok=True, result=result))
        self.assertEqual(await crypto_invoice(payment), result["bot_invoice_url"])
        self.assertEqual(post.call_args.kwargs["json"]["asset"], "BTC")
        self.assertEqual(post.call_args.kwargs["json"]["amount"], result["amount"])
        result["asset"] = "ETH"
        with self.assertRaises(ValueError):
            await crypto_invoice(payment)

    @patch("app.services.crypto_bot_pay.settings", CRYPTO_PAY_TOKEN=Secret("example"))
    @patch("app.services.crypto_bot_pay.async_session")
    async def test_signed_payment_requires_exact_coin_and_amount(self, pool, settings):
        item = order(42, "Plus", "USDT")
        item.currency, item.amount, item.invoice_id = "BTC", Decimal("0.00002011"), 92
        pool.begin.return_value.__aenter__.return_value.scalar = AsyncMock(side_effect=[item, item, item, 42, None])
        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            for coin, amount, status in [("ETH", "0.00002011", 400), ("BTC", "0.0000201", 400),
                                         ("BTC", "0.00002011", 200)]:
                body = json.dumps(dict(update_type="invoice_paid", payload=dict(
                    invoice_id=92, payload=item.reference, asset=coin, amount=amount, status="paid"))).encode()
                sig = hmac.digest(hashlib.sha256(b"example").digest(), body, "sha256").hex()
                response = await client.post("/api/crypto/webhook", data=body, headers={"crypto-pay-api-signature": sig})
                self.assertEqual(response.status, status)
                self.assertEqual(bool(item.charge), status == 200)
