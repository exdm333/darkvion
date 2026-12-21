import hashlib
import hmac
import json
import time
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from pydantic import Secret

from app.services.telegram_stars_pay import checkout, paid, refunded
from app.panel.__main__ import create_app
from app.panel.billing import login_id
from app.premium import order


class PremiumTests(unittest.IsolatedAsyncioTestCase):
    async def test_stars(self):
        item = order(32, "Pro", "XTR")
        item.created_at = datetime.now(timezone.utc)
        self.assertEqual(item.amount, 199)
        session = AsyncMock()
        query = SimpleNamespace(invoice_payload=item.reference, currency="XTR", total_amount=199,
                                from_user=SimpleNamespace(id=32), answer=AsyncMock())
        session.scalar.side_effect = [item, None, False, False, item, item, 123, None, item, item]
        await checkout(query, session, str)
        query.answer.assert_awaited_once_with(ok=True)
        await checkout(query, session, str)
        self.assertFalse(query.answer.await_args.kwargs["ok"])
        query.telegram_payment_charge_id = "test"
        message = SimpleNamespace(successful_payment=query, refunded_payment=query,
                                  from_user=query.from_user, answer=AsyncMock())
        await paid(message, session)
        self.assertEqual(item.ends_at - item.starts_at, timedelta(days=30))
        await paid(message, session)
        message.answer.assert_awaited_once()
        session.scalar.side_effect = None
        session.scalar.return_value = item
        query.total_amount = 1
        await refunded(message, session)
        self.assertIsNone(item.refunded_at)
        query.total_amount = 199
        await refunded(message, session)
        self.assertTrue(item.refunded_at)

    async def test_reject_invalid_checkout(self):
        item = order(42, "Plus", "XTR")
        item.created_at = datetime.now(timezone.utc)
        session = AsyncMock()
        session.scalar.return_value = item
        for uid, currency, amount in [(41, "XTR", 99), (42, "USDT", 99), (42, "XTR", 1)]:
            query = SimpleNamespace(invoice_payload=item.reference, currency=currency, total_amount=amount,
                                    from_user=SimpleNamespace(id=uid), answer=AsyncMock())
            await checkout(query, session, str)
            self.assertFalse(query.answer.await_args.kwargs["ok"])
        self.assertIsNone(item.reserved_at)

    @patch("app.panel.billing.settings", BOT_TOKEN=Secret("test"))
    def test_external_login(self, settings):
        data = {"id": 32, "auth_date": int(time.time())}
        body = f"auth_date={data['auth_date']}\nid=32".encode()
        data["hash"] = hmac.digest(hashlib.sha256(b"test").digest(), body, "sha256").hex()
        self.assertEqual(login_id(data), 32)
        for changes in (dict(id=1), dict(auth_date=10**400), dict(username=[]), dict(first_name="\ud800")):
            with self.assertRaises(web.HTTPUnauthorized):
                login_id(data | changes)

    @patch("app.services.crypto_bot_pay.settings", CRYPTO_PAY_TOKEN=Secret("test"))
    @patch("app.services.crypto_bot_pay.async_session")
    async def test_crypto_webhook(self, pool, settings):
        item = order(32, "Ultra", "USDT")
        item.invoice_id = 88
        session = AsyncMock()
        pool.begin.return_value.__aenter__.return_value = session
        later = datetime.now(timezone.utc) + timedelta(days=2)
        session.scalar.side_effect = [item, item, item, item, 123, later, item]
        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            path = "/api/crypto/webhook"
            self.assertEqual((await client.post(path, data=b'{}')).status, 403)

            async def post(amount):
                body = json.dumps({"update_type": "invoice_paid", "payload": {
                    "invoice_id": 88, "payload": item.reference, "amount": amount,
                    "asset": "USDT", "status": "paid"}}).encode()
                sig = hmac.digest(hashlib.sha256(b"test").digest(), body, "sha256").hex()
                response = await client.post(path, data=body, headers={"crypto-pay-api-signature": sig})
                return response.status

            self.assertEqual(await post("0.1"), 400)
            item.invoice_id = None
            self.assertEqual(await post("7.00"), 503)
            item.invoice_id = 89
            self.assertEqual(await post("7.00"), 400)
            self.assertIsNone(item.charge)
            item.invoice_id = 88
            self.assertEqual(await post("7.00"), 200)
            self.assertEqual(await post("7.00"), 200)
            self.assertEqual(item.starts_at, later)
            self.assertEqual(item.ends_at, later + timedelta(days=30))


class WebAppLocaleTests(unittest.TestCase):
    def test_public_fluent_keys_and_prices(self):
        import re
        from app.panel.__main__ import USER_PAGE, WEB_MESSAGES, STATIC
        from app.premium import PLANS

        messages = json.loads(WEB_MESSAGES)
        self.assertEqual(messages["ru"].keys(), messages["en"].keys())
        self.assertEqual(messages["ru"]["settings"], "Настройки")
        self.assertEqual(messages["en"]["settings"], "Settings")
        for filename in ("app.js", "guide.js", "inbox.js", "premium.js", "store.js", "mirror.js", "promo.js"):
            source = (STATIC / filename).read_text(encoding="utf-8")
            self.assertLessEqual(set(re.findall(r"\bui\.(\w+)", source)), messages["ru"].keys())
        for name, plan in PLANS.items():
            for locale in messages.values():
                self.assertIn(str(plan["days"]), locale["history"][name])
            self.assertIn(f'"rub": {plan["rub"]}', USER_PAGE)
            self.assertEqual(order(42, name, "XTR").amount, plan["stars"])
