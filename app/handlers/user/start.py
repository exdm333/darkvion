from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

from aiogram_i18n import I18nContext

from ...database.repositories import UserRepository
from ...callbacks import NavigationAction, NavigationCD
from ...ui.user.start_rich import cmd_start_rich

from html import escape


start_router = Router(name='start')


@start_router.message(CommandStart())
@start_router.callback_query(NavigationCD.filter(F.action == NavigationAction.START))
async def cmd_start(
    event: Message | CallbackQuery,
    i18n: I18nContext,
    user_repo: UserRepository,
    state: FSMContext
) -> None:
    user = event.from_user
    bot_data = await event.bot.me()
    rich_message = cmd_start_rich(
        i18n=i18n,
        bot_name=escape(bot_data.full_name)
    )
    if isinstance(event, Message):
        if not await user_repo.exists_user(telegram_id=user.id):
            await user_repo.create_user(
                telegram_id=user.id,
                first_name=user.first_name,
                last_name=user.last_name,
                username=user.username,
                language_code=user.language_code
            )
        await event.answer_rich(rich_message)
    elif isinstance(event, CallbackQuery):
        await event.answer()
        if isinstance(event.message, Message):
            await event.message.edit_text(
                rich_message=rich_message
            )
    await state.clear()
