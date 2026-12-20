import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message, Update
from aiogram_i18n.cores import FluentRuntimeCore
from aiogram_i18n import I18nMiddleware

from app.commands import build_command_registry, valid_prefix
from app.commands.calc import calculate
from app.commands.fake import parse_action
from app.handlers.bc_events.commands import get_commands_router
from app.middlewares.i18n_manager import I18nManager


class CalculatorTests(unittest.TestCase):
    def test_expression(self):
        for expression, expected in [('2+2', '4'), ('-2 * (3+4)', '-14'), ('2^3', '8'),
                                     ('0.1+0,2', '0.3'), ('10 / 4', '2.5')]:
            self.assertEqual(calculate(expression), expected)

    def test_invalid_expression(self):
        for expression in ['1/0', 'abs(-1)', '().__class__', '2**99999', '1'*201, '1,2,3']:
            with self.assertRaises((ValueError, ArithmeticError, SyntaxError)):
                calculate(expression)

    def test_prefix(self):
        for value in ('!', '.', '#', '⚡', '_', '$', '+'):
            self.assertTrue(valid_prefix(value))
        for value in ('', ' ', '!!', '\n', 1, 'a', 'Я', '字', '3', '٢', 'Ⅳ', '\u0301', '\u200b'):
            self.assertFalse(valid_prefix(value))

    def test_legacy_prefix_uses_defaults(self):
        parser = build_command_registry().parser
        for old in ('a', 'Я', '1'):
            self.assertIsNone(parser.parse(old+'help', old))
            for default in ('.', '!'):
                self.assertEqual(parser.parse(default+'help', old).name, 'help')


class BusinessCommands(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Bot('123456:test')
        self.bot.delete_business_messages = AsyncMock(return_value=True)
        self.bot.send_chat_action = AsyncMock(return_value=True)
        self.bot.send_message = AsyncMock()
        self.bot.send_rich_message = AsyncMock()
        self.bot.edit_message_text = AsyncMock(return_value=True)
        self.user = SimpleNamespace(command_prefix=None, is_blocked=False, language_code='ru')
        self.settings = SimpleNamespace(maintenance_mode=False)
        self.messages = AsyncMock()
        self.dp = Dispatcher(
            command_registry=build_command_registry(),
            user_repo=SimpleNamespace(get_user=AsyncMock(return_value=self.user),
                                      toggle_text_mode=AsyncMock(return_value=True), session=AsyncMock()),
            setting_repo=SimpleNamespace(get_settings=AsyncMock(return_value=self.settings)),
            message_repo=self.messages
        )
        self.core = FluentRuntimeCore(
            path=Path(__file__).parents[1] / 'app' / 'locales' / '{locale}',
            default_locale='ru'
        )
        I18nMiddleware(core=self.core, manager=I18nManager()).setup(self.dp)
        await self.core.startup()
        self.dp.include_router(get_commands_router())
        for path in ('app.filters.is_dot_command', 'app.middlewares.i18n_manager'):
            mock = patch(path + '.get_bc_owner', AsyncMock(return_value={'id': 100}))
            mock.start()
            self.addCleanup(mock.stop)

    async def asyncTearDown(self):
        await self.dp['command_registry'].get('fake').close()
        await self.core.shutdown()
        await self.bot.session.close()

    async def dispatch(self, text, actor=100, **extra):
        event = Message.model_validate(dict(
            message_id=15, date=12345, business_connection_id='connection', text=text,
            chat={'id': 200, 'type': 'private'},
            from_user={'id': actor, 'first_name': 'Test', 'is_bot': False}, **extra
        ))
        await self.dp.feed_update(self.bot, Update(update_id=1, business_message=event))

    async def test_edit(self):
        await self.dispatch('.calc 2 + 2')
        self.bot.edit_message_text.assert_awaited_once_with(
            business_connection_id='connection', chat_id=200, message_id=15, text='4', parse_mode=None
        )
        self.messages.save_message.assert_awaited_once()
        self.bot.send_message.assert_not_awaited()

    async def test_flags(self):
        await self.dispatch('!calc -2 + 6 --to-bot')
        self.bot.send_message.assert_awaited_with(chat_id=100, text='4', parse_mode=None)
        await self.dispatch('.upper -tb Hello  WORLD --lower')
        self.bot.send_message.assert_awaited_with(chat_id=100, text='hello  world', parse_mode=None)
        await self.dispatch('.rand -8 -8 -tb')
        self.bot.send_message.assert_awaited_with(chat_id=100, text='-8', parse_mode=None)
        await self.dispatch('.upper -tb -- -tb')
        self.bot.send_message.assert_awaited_with(chat_id=100, text='-TB', parse_mode=None)
        self.bot.edit_message_text.assert_not_awaited()

    async def test_filter(self):
        await self.dispatch('.calc 2+2', actor=200)
        await self.dispatch('!calc 2+2', sender_business_bot={'id': 9, 'first_name': 'B', 'is_bot': True})
        await self.dispatch('.unknown text')
        await self.dispatch('just a message')
        self.user.command_prefix = '#'
        await self.dispatch('.calc 2+2')
        await self.dispatch('!calc 2+2')
        self.settings.maintenance_mode = True
        await self.dispatch('#calc 2+2')
        self.settings.maintenance_mode = False
        self.user.is_blocked = True
        await self.dispatch('#calc 2+2')
        self.bot.send_message.assert_not_awaited()
        self.bot.edit_message_text.assert_not_awaited()
        self.user.is_blocked = False
        await self.dispatch('#calc 3*5')
        self.assertEqual(self.bot.edit_message_text.await_args.kwargs['text'], '15')

    @patch('app.core.settings.ADMIN_WEBAPP_URL', 'https://example.org/admin')
    async def test_help_button(self):
        self.bot.me = AsyncMock(return_value=SimpleNamespace(username='example_bot'))
        await self.dispatch('.help')
        markup = self.bot.edit_message_text.await_args.kwargs['reply_markup']
        self.assertEqual(markup.inline_keyboard[0][0].url, 'https://t.me/example_bot?startapp=commands')

    @patch('app.core.settings.ADMIN_WEBAPP_URL', 'https://example.org/admin')
    async def test_help_and_errors(self):
        for lang in ('ru', 'en'):
            self.user.language_code = lang
            await self.dispatch('!help -tb')
            markup = self.bot.send_message.await_args.kwargs['reply_markup']
            self.assertEqual(markup.inline_keyboard[0][0].web_app.url, 'https://example.org/app?view=commands')
            for text in ('.calc 1/0', '.calc', '.calc 1 -bad -tb'):
                await self.dispatch(text)
                self.assertEqual(self.bot.send_message.await_args.kwargs['chat_id'], 100)
                self.assertNotIn('cmd-', self.bot.send_message.await_args.kwargs['text'])
        self.bot.edit_message_text.assert_not_awaited()

    async def test_no_edit_rights(self):
        self.bot.edit_message_text.side_effect = TelegramBadRequest(method=None, message='cannot edit')
        await self.dispatch('.calc 3*3')
        self.bot.send_message.assert_awaited_with(chat_id=100, text='9', parse_mode=None)

    async def test_fake_actions(self):
        for args, action, seconds in [
            ('', 'typing', 10), ('30', 'typing', 30), ('typing 60', 'typing', 60),
            ('photo 30', 'upload_photo', 30), ('video', 'upload_video', 10),
            ('voice 1', 'record_voice', 1), ('file 300', 'upload_document', 300),
            ('round', 'record_video_note', 10), ('upload_voice', 'upload_voice', 10),
        ]:
            with self.subTest(args=args):
                self.assertEqual(parse_action(args), (action, seconds))
                await self.dispatch('.fake ' + args)
                self.bot.send_chat_action.assert_awaited_with(
                    business_connection_id='connection', chat_id=200, action=action)
        self.bot.edit_message_text.assert_not_awaited()
        self.assertEqual(self.bot.delete_business_messages.await_count, 9)
        self.assertIn('успешно', self.bot.send_message.await_args.kwargs['text'])

    async def test_fake_replace_stop_and_private_feedback(self):
        command = self.dp['command_registry'].get('fake')
        await self.dispatch('!fake 300')
        first = command.tasks['connection', 200]
        await self.dispatch('.fake video 60 -tb')
        self.assertTrue(first.cancelled())
        self.assertEqual(self.bot.send_message.await_args.kwargs['chat_id'], 100)
        self.assertIn('60', self.bot.send_message.await_args.kwargs['text'])
        await self.dispatch('.fake stop')
        self.assertFalse(command.tasks)
        self.assertEqual(self.bot.send_chat_action.await_count, 2)

    async def test_fake_invalid(self):
        for args in ('0', '301', 'photo -1', 'video 0', 'sticker 2.5', 'file 2 3', 'unknown'):
            await self.dispatch('.fake ' + args)
            self.assertEqual(self.bot.send_message.await_args.kwargs['chat_id'], 100)
        self.bot.send_chat_action.assert_not_awaited()
        self.bot.edit_message_text.assert_not_awaited()

    async def test_fake_refresh(self):
        command = self.dp['command_registry'].get('fake')
        with patch('app.commands.fake.asyncio.sleep', new_callable=AsyncMock) as sleep:
            await self.dispatch('.fake 10')
            await command.tasks['connection', 200]
        self.assertEqual(self.bot.send_chat_action.await_count, 3)
        self.assertEqual(sleep.await_count, 2)
        self.assertFalse(command.tasks)

    async def test_fake_forbidden(self):
        self.bot.send_chat_action.side_effect = TelegramBadRequest(method=None, message='forbidden')
        await self.dispatch('.fake photo')
        self.assertEqual(self.bot.send_message.await_args.kwargs['chat_id'], 100)
        self.assertFalse(self.dp['command_registry'].get('fake').tasks)

    async def test_private_cleanup(self):
        await self.dispatch('.calc 3+5 -tb')
        self.bot.delete_business_messages.assert_awaited_once_with(
            business_connection_id='connection', message_ids=[15])
        self.assertIn('успешно', self.bot.send_message.await_args_list[0].kwargs['text'])
        self.assertEqual(self.bot.send_message.await_args.kwargs['text'], '8')
        self.messages.save_message.assert_not_awaited()

    async def test_failed_cleanup_and_bad_input(self):
        self.bot.delete_business_messages.side_effect = TelegramBadRequest(method=None, message='denied')
        await self.dispatch('.calc 1/0')
        answers = ' '.join(call.kwargs['text'] for call in self.bot.send_message.await_args_list)
        self.assertNotIn('успешно', answers)
        self.assertIn('удалить', answers)
        self.messages.save_message.assert_awaited_once()

    async def test_modes(self):
        for name in ('bold', 'italic', 'underline', 'monospace', 'kawaii', 'tsundere', 'yandere', 'leet'):
            await self.dispatch('.' + name)
            self.assertIn(name, self.bot.send_message.await_args.kwargs['text'])
        self.dp['user_repo'].toggle_text_mode.assert_awaited_with(100, 'leet', set())
        self.bot.edit_message_text.assert_not_awaited()
        self.assertEqual(self.bot.delete_business_messages.await_count, 8)

    async def test_switch(self):
        reply = dict(message_id=7, date=12300, text='Ghbdtn!', chat={'id': 200, 'type': 'private'},
                     from_user={'id': 100, 'first_name': 'Test', 'is_bot': False})
        await self.dispatch('.switch', reply_to_message=reply)
        edit = self.bot.edit_message_text.await_args.kwargs
        self.assertEqual((edit['message_id'], edit['text']), (7, 'Привет!'))
        self.assertEqual(self.bot.delete_business_messages.await_args.kwargs['message_ids'], [15])
        reply['from_user']['id'] = 200
        await self.dispatch('.switch', reply_to_message=reply)
        self.bot.edit_message_text.assert_awaited_once()
        self.assertEqual(self.bot.send_message.await_args.kwargs['text'], 'Привет!')

    async def test_type(self):
        with patch('app.commands.text.asyncio.sleep', new_callable=AsyncMock):
            await self.dispatch('.type тест')
        self.assertEqual([c.kwargs['text'] for c in self.bot.edit_message_text.await_args_list],
                         ['т', 'те', 'тес', 'тест'])
        self.bot.delete_business_messages.assert_not_awaited()

    async def test_formatting(self):
        from app.commands.text import transform, switch_layout
        from aiogram.types import MessageEntity

        self.assertEqual(switch_layout('Руддщ'), 'Hello')
        event = SimpleNamespace(text='😀 Test @Test', entities=[
            MessageEntity(type='mention', offset=8, length=5)])
        text, entities = transform(event, {'bold', 'leet', 'underline'}, self.core)
        self.assertEqual(text, '😀 7357 @Test')
        self.assertEqual(entities[0].length, 13)
        self.assertEqual({e.type for e in entities}, {'bold', 'underline', 'mention'})
        for style in ('kawaii', 'tsundere', 'yandere'):
            text, _ = transform(event, {style}, lambda key: self.core.get(key, 'ru'))
            self.assertGreater(len(text), len(event.text))

    async def test_auto_modes_only_owner(self):
        from app.handlers.bc_events.new_messages import cmd_new_message
        self.user.text_modes = ['bold']
        owner = {'id': 100, 'first_name': 'Test', 'last_name': None, 'username': None}
        with patch('app.handlers.bc_events.new_messages.get_bc_owner', AsyncMock(return_value=owner)):
            for actor in (100, 200):
                event = Message.model_validate(dict(
                    message_id=15, date=12345, business_connection_id='connection', text='Hello',
                    chat={'id': 200, 'type': 'private'},
                    from_user={'id': actor, 'first_name': 'Test', 'is_bot': False}
                ))
                await cmd_new_message(event, self.bot, AsyncMock(), self.dp['user_repo'],
                                      self.dp['setting_repo'], self.core, self.messages)
        self.bot.edit_message_text.assert_awaited_once()
        self.assertEqual(self.bot.edit_message_text.await_args.kwargs['entities'][0].type, 'bold')
        self.assertEqual(self.messages.save_message.await_count, 2)
