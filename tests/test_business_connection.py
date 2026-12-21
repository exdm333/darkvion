import unittest
from unittest.mock import AsyncMock, MagicMock, patch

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
        self.session.execute.return_value = MagicMock(rowcount=1)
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
        self.cache.delete.assert_awaited_once_with('business_connection:42:conn')
        calls = self.bot.send_message.await_args_list
        self.assertEqual([call.kwargs['chat_id'] for call in calls], [5000000001] * 3)
        self.assertEqual([call.kwargs['text'] for call in calls], [
            'automation-enabled', 'automation-disabled', 'automation-enabled'
        ])

    async def test_ignored_connection_does_not_send_or_repopulate_stale_cache(self):
        self.session.execute.return_value.rowcount = 0
        await cmd_business_connection(self.connected, self.bot, str, self.session)
        self.bot.send_message.assert_not_awaited()
        self.cache.set.assert_not_awaited()
        self.cache.delete.assert_awaited_once_with('business_connection:42:conn')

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

    async def test_connection_cache_is_scoped_to_bot_and_falls_back_to_telegram(self):
        self.cache.get.side_effect = [RedisError(), 'not-json', '{"id":101}']
        self.cache.set.side_effect = TimeoutError()
        self.bot.get_business_connection.return_value = self.connected
        with self.assertLogs('app.utils.bc_cache', level='WARNING'):
            for _ in range(2):
                self.assertEqual((await get_bc_owner(self.bot, 'conn'))['id'], 100)
        self.cache.get.assert_awaited_with('business_connection:42:conn')
        self.bot.id = 43
        self.assertEqual((await get_bc_owner(self.bot, 'conn'))['id'], 101)
        self.cache.get.assert_awaited_with('business_connection:43:conn')
        self.assertEqual(self.bot.get_business_connection.await_count, 2)

    async def test_business_events_resolve_once_and_require_registered_unblocked_owner(self):
        from aiogram.types import Update
        from app.database.models import User
        from app.middlewares.di import DIMiddleware
        from app.middlewares.i18n_manager import I18nManager

        pool = MagicMock()
        session = pool.return_value.__aenter__.return_value
        session.scalar.side_effect = [None, User(is_blocked=True), User(is_blocked=False, language_code='en')]
        handler = AsyncMock()
        event = Update.model_validate({'update_id': 7, 'deleted_business_messages': {
            'business_connection_id': 'conn', 'chat': {'id': 2, 'type': 'private'}, 'message_ids': [1]}})
        self.cache.get.return_value = '{"id":100}'
        middleware = DIMiddleware(pool)
        for _ in range(3):
            await middleware(handler, event, {'bot': self.bot})
        handler.assert_awaited_once()
        data = handler.await_args.args[1]
        self.assertEqual(data['owner']['id'], 100)
        self.assertEqual(await I18nManager().get_locale(event, **data), 'en')
        self.assertEqual(self.cache.get.await_count, 3)
        self.assertEqual(session.scalar.await_count, 3)

    async def test_delete_waits_for_incoming_message_in_same_chat_only(self):
        import asyncio
        from aiogram.types import Update
        from app.database.models import User
        from app.middlewares.di import DIMiddleware

        pool = MagicMock()
        pool.return_value.__aenter__.return_value.scalar.return_value = User(is_blocked=False)
        self.cache.get.return_value = '{"id":100}'
        middleware = DIMiddleware(pool)
        started, release = asyncio.Event(), asyncio.Event()
        order = []

        async def handler(event, data):
            if event.update_id == 1:
                started.set()
                await release.wait()
            order.append(event.update_id)

        async def dispatch(index, chat):
            values = {'business_connection_id': 'conn', 'chat': {'id': chat, 'type': 'private'}}
            if index == 1:
                values.update(message_id=7, date=12345, from_user={'id': chat, 'first_name': 'A', 'is_bot': False})
                update = Update(update_id=index, business_message=values)
            else:
                update = Update(update_id=index, deleted_business_messages=dict(values, message_ids=[7]))
            await middleware(handler, update, {'bot': self.bot})

        async with asyncio.timeout(2), asyncio.TaskGroup() as tasks:
            tasks.create_task(dispatch(1, 200))
            await started.wait()
            tasks.create_task(dispatch(2, 200))
            await asyncio.sleep(0)
            await dispatch(3, 300)
            release.set()
        self.assertEqual(order, [3, 1, 2])
