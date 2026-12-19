from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...core import settings
from ...database.repositories import UserRepository
from ...keyboards.inline.user import app_button


start_router = Router(name='start')
PAGES = {
    'start': '', 'app': '', 'profile': 'profile', 'id': 'profile',
    'help': 'commands', 'settings': 'settings', 'language': 'settings',
    'prefix': 'settings', 'premium': 'premium', 'connect': 'connect',
    'pin': 'pin', 'notifications': 'notifications',
}


@start_router.message(Command(*PAGES), F.chat.type == 'private')
async def cmd_start(
    event: Message,
    i18n: I18nContext,
    user_repo: UserRepository,
    state: FSMContext
) -> None:
    user = event.from_user
    if not await user_repo.exists_user(telegram_id=user.id):
        await user_repo.create_user(
            telegram_id=user.id, first_name=user.first_name, last_name=user.last_name,
            username=user.username, language_code=user.language_code or settings.DEFAULT_LOCALE
        )
        await user_repo.session.commit()
    await state.clear()
    if not settings.ADMIN_WEBAPP_URL:
        await event.answer(i18n('app-unavailable'))
        return
    parts = (event.text or event.caption).split()
    command = parts[0].split('@')[0][1:]
    page = 'commands' if command == 'start' and parts[1:] == ['commands'] else PAGES[command]
    label = i18n('app-' + page) if page else i18n('start-btn-app')
    await event.answer('Darkvion', reply_markup=app_button(label, page))
