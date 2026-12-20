import unittest
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import BusinessConnection
from redis.exceptions import RedisError

from app.handlers.bc_events.bot_connect import cmd_business_connection
from app.utils.bc_cache import get_bc_owner


class BusinessConnectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = AsyncMock()
        self.bot.id = 42
        self.session = AsyncMock()
        self.connected = BusinessConnection.model_validate({
            'id': 'conn', 'date': 12345, 'user_chat_id': 5000000001, 'is_enabled': True,
            'user': {'id': 100, 'first_name': 'Test', 'is_bot': False},
        })
        self.disconnected = self.connected.model_copy(update={'is_enabled': False})
        self.cache = self.enterContext(patch('app.utils.bc_cache.redis', new_callable=AsyncMock))

    async def test_connect_disconnect_reconnect(self):
        for event in (self.connected, self.disconnected, self.connected):
            await cmd_business_connection(event, self.bot, str, self.session)
        self.assertEqual(self.session.commit.await_count, 3)
        records = [call.args[0].compile().params for call in self.session.execute.await_args_list]
        self.assertEqual([r['enabled'] for r in records], [True, False, True])
        self.assertEqual(records[0]['connected_at'], self.connected.date)
        self.assertGreater(records[1]['disconnected_at'], self.connected.date)
        self.assertEqual(self.cache.set.await_count, 2)
        self.cache.delete.assert_awaited_once_with('business_connection:conn')
        calls = self.bot.send_message.await_args_list
        self.assertEqual([call.kwargs['chat_id'] for call in calls], [5000000001] * 3)
        self.assertEqual([call.kwargs['text'] for call in calls], [
            'automation-enabled', 'automation-disabled', 'automation-enabled'
        ])

    async def test_storage_error_does_not_suppress_delivery(self):
        self.session.execute.side_effect = TimeoutError()
        with self.assertLogs('app.handlers.bc_events.bot_connect', level='WARNING'):
            await cmd_business_connection(self.disconnected, self.bot, str, self.session)
        self.session.rollback.assert_awaited_once()
        self.cache.delete.assert_awaited_once()
        self.bot.send_message.assert_awaited_once()

    async def test_cache_error_does_not_suppress_delivery(self):
        self.cache.set.side_effect = RedisError()
        self.cache.delete.side_effect = TimeoutError()
        with self.assertLogs('app.handlers.bc_events.bot_connect', level='WARNING'):
            for event in (self.connected, self.disconnected):
                await cmd_business_connection(event, self.bot, str, self.session)
        self.assertEqual(self.bot.send_message.await_count, 2)

    async def test_disabled_connection_is_not_cached_again(self):
        self.cache.get.return_value = None
        self.bot.get_business_connection.return_value = self.disconnected
        self.assertIsNone(await get_bc_owner(self.bot, 'conn'))
        self.cache.set.assert_not_awaited()

    async def test_blocked_bot_logs_delivery_failure(self):
        self.bot.send_message.side_effect = TelegramForbiddenError(method=AsyncMock(), message='blocked')
        with self.assertLogs('app.handlers.bc_events.bot_connect', level='WARNING') as logs:
            await cmd_business_connection(self.disconnected, self.bot, str, self.session)
        self.assertIn('TelegramForbiddenError', logs.output[0])
        self.cache.delete.assert_awaited_once()
