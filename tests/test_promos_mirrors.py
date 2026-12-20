import asyncio
import base64
import json
import time
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import urlencode

from aiohttp import web
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.keyboards.inline.user import app_url
from app.panel.mirrors import register, signed_launch
from app.panel.promos import discounted, new_promo
from app.services.mirrors import cipher, current_bot, decrypt, poll


class PromoTests(unittest.TestCase):
    def test_rewards(self):
        data = dict(code='welcome-1', uses=1, valid=14, kind='gift', plan='Pro', days=7)
        gift = new_promo(data)
        self.assertEqual((gift.code, gift.days, gift.percent), ('WELCOME-1', 7, None))
        sale = new_promo(dict(data, kind='discount', percent=25))
        self.assertEqual((sale.percent, sale.plan), (25, None))
        for bad in [dict(days=True), dict(plan='Free'), dict(code='x'), dict(uses=0),
                    dict(valid=-1), dict(kind='discount', percent=100)]:
            with self.assertRaises(web.HTTPBadRequest):
                new_promo(data | bad)

    def test_rounding(self):
        self.assertEqual(discounted(99, 50, False), 50)
        self.assertEqual(discounted(2, 99, False), 1)
        self.assertEqual(discounted(7, 17, True), Decimal('5.81'))


class MirrorTests(unittest.IsolatedAsyncioTestCase):
    def test_only_telegram_can_sign(self):
        key = Ed25519PrivateKey.generate()
        payload = {'auth_date': str(int(time.time())), 'user': json.dumps({'id': 42, 'first_name': 'Test'})}
        data = '\n'.join(f'{k}={v}' for k, v in sorted(payload.items()))
        signature = key.sign(f'54321:WebAppData\n{data}'.encode())
        payload.update(hash='untrusted', signature=base64.urlsafe_b64encode(signature).decode().rstrip('='))
        raw = urlencode(payload)
        with patch('app.panel.mirrors.TELEGRAM', key.public_key()):
            self.assertEqual(signed_launch(54321, raw).user.id, 42)
            for bot, value in [(1, raw), (54321, raw+'&user=x'), (54321, raw.replace('Test', 'Fake'))]:
                with self.assertRaises(ValueError):
                    signed_launch(bot, value)

    async def test_no_primary_bot(self):
        with patch('app.panel.mirrors.settings') as config, patch('app.panel.mirrors.Bot') as bot:
            config.BOT_TOKEN.get_secret_value.return_value = '123:secret'
            with self.assertRaises(web.HTTPBadRequest):
                await register(1, '123:'+'x'*35)
            bot.assert_not_called()

    async def test_poll_updates(self):
        item = SimpleNamespace(id=1, bot_id=321, encrypted=cipher().encrypt(b'321:test').decode())
        self.assertEqual(decrypt(item.encrypted), '321:test')
        event = SimpleNamespace(update_id=77, message=None, pre_checkout_query=None)
        payment = SimpleNamespace(update_id=78, message=None, pre_checkout_query=object())
        dispatcher = AsyncMock()
        links = []

        async def handler(bot, update):
            links.append(app_url('profile'))

        dispatcher.feed_update.side_effect = handler
        with patch('app.services.mirrors.Bot') as factory, patch('app.services.mirrors.heartbeat'), \
                patch('app.utils.set_commands'):
            bot = factory.return_value.__aenter__.return_value
            bot.get_webhook_info = AsyncMock(return_value=SimpleNamespace(url=''))
            bot.get_updates = AsyncMock(side_effect=[[event, payment], asyncio.CancelledError()])
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.create_task(poll(dispatcher, item, None))
            self.assertEqual(bot.get_updates.await_args.kwargs['offset'], 79)
            dispatcher.feed_update.assert_awaited_once_with(bot, event)
            self.assertIn('view=profile&mirror=321', links[0])
            self.assertIsNone(current_bot.get())
