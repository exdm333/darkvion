from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...core import settings
from ...database.repositories import UserRepository
from ...keyboards.inline.user import app_button, start_menu


start_router = Router(name='start')


@start_router.message(Command('start', 'help'), F.chat.type == 'private')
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
    if command == 'help' or parts[1:] == ['commands']:
        await event.answer('Darkvion', reply_markup=app_button(i18n('app-commands'), 'commands'))
        return
    await event.answer(i18n('start-welcome'), reply_markup=start_menu(i18n))
