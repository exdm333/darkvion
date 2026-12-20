import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp.test_utils import TestClient, TestServer
from aiohttp import web
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

from app.database.models import Message as StoredMessage, Notification
from app.database.repositories import MessageRepository
from app.handlers.bc_events.edited_messages import cmd_edited_messages
from app.handlers.bc_events.notifications import publish_edit
from app.handlers.bc_events.deleted_messages import cmd_deleted_messages
from app.panel.notifications import public_event, setup_notifications


class NotificationTests(unittest.IsolatedAsyncioTestCase):
    @patch('app.core.settings.ADMIN_WEBAPP_URL', 'https://test.example/admin')
    async def test_edit_then_delete(self):
        session = MagicMock(commit=AsyncMock())
        events = []

        def insert(rows):
            for row in rows:
                row.id = len(events) + 1
                events.append(row)

        session.add_all.side_effect = insert
        session.add.side_effect = lambda row: insert([row])
        session.scalar = AsyncMock(side_effect=lambda stmt: events[0] if events else None)
        stored = StoredMessage(id=101, sender_data={'telegram_id': 200}, content_type='text',
                               message_text='original', message_data={})
        repo = MessageRepository(session)
        repo.incoming = AsyncMock(return_value=[stored])
        user = SimpleNamespace(notify_on_edit=True, notify_on_delete=True, is_blocked=False)
        users = SimpleNamespace(get_user=AsyncMock(return_value=user))
        bot = AsyncMock()
        bot.send_message.return_value.message_id = 81
        owner = AsyncMock(return_value={'id': 100})
        args = (bot, users, repo, lambda key, **values: key + values.get('count', ''))
        with patch('app.handlers.bc_events.edited_messages.get_bc_owner', owner), \
                patch('app.handlers.bc_events.deleted_messages.get_bc_owner', owner):
            for index, text in enumerate(['first', 'first', 'second']):
                message = Message.model_validate(dict(
                    message_id=15, date=12345, edit_date=12346 + index, business_connection_id='conn', text=text,
                    chat={'id': 200, 'type': 'private'},
                    from_user={'id': 200, 'first_name': 'Test', 'is_bot': False}
                ))
                await cmd_edited_messages(message, *args)
            deletion = SimpleNamespace(business_connection_id='conn', chat=message.chat, message_ids=[15])
            await cmd_deleted_messages(deletion, *args)
            user.notify_on_delete = False
            await cmd_deleted_messages(deletion, *args)
        repo.incoming.assert_awaited_with(100, 200, [15])
        self.assertEqual([[v['text'] for v in event.versions] for event in events],
                         [['original', 'first', 'second'], ['second']])
        self.assertEqual(events[0].versions[1]['edited_at'], '1970-01-01T03:25:46+00:00')
        self.assertEqual(events[0].versions[2]['edited_at'], '1970-01-01T03:25:48+00:00')
        self.assertEqual(events[0].edited_message_id, stored.id)
        self.assertEqual(bot.send_message.await_count, 2)
        bot.edit_message_text.assert_awaited_once()
        edit = bot.edit_message_text.await_args.kwargs
        self.assertEqual(edit['chat_id'], 100)
        self.assertEqual(edit['message_id'], 81)
        self.assertEqual(edit['text'], 'app-edit-count2')
        self.assertEqual(edit['reply_markup'], bot.send_message.await_args_list[0].kwargs['reply_markup'])
        delivery = bot.send_message.await_args.kwargs
        self.assertEqual(delivery['chat_id'], 100)
        self.assertNotIn('second', delivery['text'])
        self.assertEqual(delivery['reply_markup'].inline_keyboard[0][0].web_app.url,
                         'https://test.example/app?view=notifications%2F2')

    async def test_fast_edit_waits_for_original(self):
        stored = StoredMessage(id=101, content_type='text', message_text='original', message_data={})
        repo = MessageRepository(MagicMock(scalar=AsyncMock(return_value=None)))
        repo.incoming = AsyncMock(side_effect=[[], [stored]])
        users = AsyncMock()
        users.get_user.return_value = SimpleNamespace(notify_on_edit=True, is_blocked=False)
        message = Message.model_validate(dict(
            message_id=15, date=12345, business_connection_id='conn', text='new',
            chat={'id': 200, 'type': 'private'},
            from_user={'id': 200, 'first_name': 'Test', 'is_bot': False}
        ))
        with patch('app.handlers.bc_events.edited_messages.get_bc_owner', return_value={'id': 100}), \
                patch('app.handlers.bc_events.edited_messages.publish_edit') as deliver:
            await cmd_edited_messages(message, AsyncMock(), users, repo, MagicMock())
            deliver.assert_awaited_once()
            self.assertEqual([v['text'] for v in deliver.await_args.args[-1].versions], ['original', 'new'])

    async def test_replaces_only_deleted_notice(self):
        bot = AsyncMock()
        session = AsyncMock()
        history = Notification(id=4, telegram_id=100, notice_id=81, versions=[{}, {}, {}])
        bot.send_message.return_value.message_id = 82
        bot.edit_message_text.side_effect = [
            TelegramBadRequest(method=MagicMock(), message='Bad Request: message to edit not found'),
            TelegramBadRequest(method=MagicMock(), message='Bad Request: message is not modified'),
        ]
        for _ in range(2):
            await publish_edit(session, bot, lambda key, **values: key, history)
        bot.send_message.assert_awaited_once()
        self.assertEqual(history.notice_id, 82)
        self.assertEqual(bot.edit_message_text.await_args.kwargs['message_id'], 82)

    def test_metadata_hides_telegram_file_ids(self):
        event = Notification(id=1, telegram_id=100, sender={}, kind='deleted', created_at=datetime.now(timezone.utc),
                             versions=[{'type': 'photo', 'text': None,
                                        'data': {'file_ids': ['secret'], 'caption': 'picture'}}])
        self.assertNotIn('versions', public_event(event))
        data = public_event(event, True)
        self.assertEqual(data['message_type'], 'photo')
        self.assertNotIn('secret', str(data))
        self.assertEqual(data['versions'][0]['text'], 'picture')

    async def test_inbox_shows_latest_type_without_versions(self):
        now = datetime.now(timezone.utc)
        event = SimpleNamespace(id=1, kind='edited', sender={}, created_at=now, updated_at=now)
        app = web.Application()
        setup_notifications(app, lambda raw: 43, AsyncMock(), AsyncMock())
        with patch('app.panel.notifications.async_session') as sessions:
            session = sessions.return_value.__aenter__.return_value
            result = MagicMock()
            result.all.return_value = [(event, 2, 'video')]
            session.execute = AsyncMock(return_value=result)
            async with TestClient(TestServer(app)) as client:
                response = await client.get('/api/me/notifications')
                item = (await response.json())['items'][0]
                self.assertEqual(item['message_type'], 'video')
                self.assertEqual(item['edit_count'], 1)
                self.assertNotIn('versions', item)
        event.versions = [
            {'type': 'photo', 'text': None, 'data': {'caption': 'picture'}},
            {'type': 'video', 'text': None, 'data': {'caption': 'clip'}},
        ]
        detail = public_event(event, True)
        self.assertEqual(detail['message_type'], 'video')
        self.assertEqual([v['type'] for v in detail['versions']], ['photo', 'video'])

    async def test_lookup_and_media_require_owner(self):
        app = web.Application()
        check = AsyncMock()
        avatar = AsyncMock(return_value=web.Response(body=b'avatar'))
        setup_notifications(app, lambda raw: 43, check, avatar)
        with patch('app.panel.notifications.async_session') as sessions:
            session = sessions.return_value.__aenter__.return_value
            session.scalar.return_value = None
            async with TestClient(TestServer(app)) as client:
                for path in ('/7', '/7/file/0', '/7/file/1', '/7/avatar'):
                    response = await client.get('/api/me/notifications' + path + '?telegram_id=42')
                    self.assertEqual(response.status, 404)
                    check.assert_awaited_with(session, 43)
                    stmt = session.scalar.await_args.args[0]
                    self.assertEqual(set(stmt.compile().params.values()), {43, 7})

                avatar.assert_not_awaited()
                session.scalar.return_value = {'telegram_id': 200}
                response = await client.get('/api/me/notifications/7/avatar?telegram_id=42')
                self.assertEqual(await response.read(), b'avatar')
                self.assertEqual(avatar.await_args.args[1], 200)
                session.scalar.return_value = {}
                response = await client.get('/api/me/notifications/7/avatar')
                self.assertEqual(response.status, 204)
                avatar.assert_awaited_once()
