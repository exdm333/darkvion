import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp.test_utils import TestClient, TestServer

from app.core.config import Config
from app.panel.__main__ import create_app
from app.panel.broadcast import Broadcast, format_text, keyboard
from app.services.payment_methods import defaults, validate


class OperationsTests(unittest.IsolatedAsyncioTestCase):
    def test_formatting(self):
        self.assertEqual(format_text('<b>A & <i>B</i></b> <x>', None),
                         '<b>A &amp; <i>B</i></b> &lt;x&gt;')
        self.assertEqual(format_text('', True), '')
        for value in ('<i>', '</b>', ' ', '<b><code>x</code></b>', 'a' * 4097):
            with self.assertRaises(ValueError):
                format_text(value, None)
        with self.assertRaises(ValueError):
            format_text('a' * 1025, True)

    def test_buttons(self):
        link = dict(label='Open', url='https://example.com')
        self.assertEqual(keyboard([link]).inline_keyboard[0][0].url, link['url'])
        for url in ('https://', 'javascript:alert(1)', 'https://a@b.org', 'https://a b'):
            with self.assertRaises(ValueError):
                keyboard([dict(link, url=url)])
        with self.assertRaises(ValueError):
            keyboard([link] * 7)

    def test_postgres_credentials_round_trip(self):
        from sqlalchemy.engine import make_url

        config = Config(DATABASE_USERNAME='user@host', DATABASE_PASSWORD='a/b#c@%20+asyncpg?')
        url = make_url(config.database_url)
        self.assertEqual(url.username, 'user@host')
        self.assertEqual(url.password, 'a/b#c@%20+asyncpg?')

    def test_methods(self):
        self.assertIsNone(Config(CRYPTO_PAY_TOKEN='').CRYPTO_PAY_TOKEN)
        for provider in ('stars', 'usdt'):
            method = defaults(provider)
            self.assertEqual(validate(provider, method), defaults(provider))
            for invalid in (False, 0, -1, 4.5, '99', 1000001):
                method['prices']['Plus'] = invalid
                with self.assertRaises(ValueError):
                    validate(provider, method)

    async def test_owner_only(self):
        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            for path in ('/api/broadcast', '/api/payment-methods'):
                self.assertEqual((await client.get(path)).status, 401)
            self.assertEqual((await client.post('/api/broadcast/start')).status, 401)
            self.assertEqual((await client.put('/api/payment-methods')).status, 401)

    @patch('app.panel.broadcast.Bot')
    async def test_photo_reuse_and_errors(self, factory):
        bot = factory.return_value.__aenter__.return_value
        photo = SimpleNamespace(photo=[SimpleNamespace(file_id='reusable')])
        bot.send_photo = AsyncMock(side_effect=[photo, TimeoutError(), photo])
        job = Broadcast()
        job.progress.update(total=3)
        await job.run([1, 2, 3], 'hello', 'original', None)
        self.assertEqual(job.progress, dict(total=3, sent=2, failed=1, state='done'))
        self.assertEqual(bot.send_photo.await_args.kwargs['photo'], 'reusable')

    @patch('app.panel.broadcast.Bot')
    async def test_stop(self, factory):
        job = Broadcast()
        job.progress.update(total=2)
        bot = factory.return_value.__aenter__.return_value
        bot.send_message = AsyncMock(side_effect=lambda **kwargs: job.stop.set())
        await job.run([1, 2], 'hello', None, None)
        self.assertEqual(job.progress['state'], 'stopped')
        bot.send_message.assert_awaited_once()

    @patch('app.panel.billing.stars_invoice', new_callable=AsyncMock)
    @patch('app.panel.billing.async_session')
    @patch('app.panel.__main__.profile_user', new_callable=AsyncMock)
    @patch('app.panel.__main__.telegram_user_id', return_value=42)
    async def test_disabled_or_changed_price(self, uid, profile, sessions, invoice):
        session = sessions.begin.return_value.__aenter__.return_value
        method = defaults('stars')
        session.scalar = AsyncMock(return_value=method)
        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            for enabled, price in ((False, 99), (True, 123)):
                method['enabled'] = enabled
                method['prices']['Plus'] = price
                response = await client.post('/api/me/premium/Plus', headers={'X-Expected-Amount': '99'})
                self.assertEqual(response.status, 409)
        invoice.assert_not_awaited()
