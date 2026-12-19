from html import escape
from urllib.parse import urljoin

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from aiogram_i18n import I18nContext

from ...callbacks import NavigationAction, NavigationCD
from ...core import settings
from ...database.repositories import UserRepository
from ...ui.user.start_rich import cmd_start_rich


start_router = Router(name='start')


@start_router.message(Command("app"), F.chat.type == "private")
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
    rich_message = cmd_start_rich(i18n=i18n, bot_name=escape(bot_data.full_name))
    if isinstance(event, Message):
        if not await user_repo.exists_user(telegram_id=user.id):
            await user_repo.create_user(
                telegram_id=user.id,
                first_name=user.first_name,
                last_name=user.last_name,
                username=user.username,
                language_code=user.language_code or settings.DEFAULT_LOCALE
            )
        markup = None
        if event.chat.type == "private" and settings.ADMIN_WEBAPP_URL:
            button = InlineKeyboardButton(
                text=i18n("start-btn-app"),
                web_app=WebAppInfo(url=urljoin(settings.ADMIN_WEBAPP_URL, "/app")),
            )
            markup = InlineKeyboardMarkup(inline_keyboard=[[button]])
        if markup and (event.text or event.caption or "").startswith("/app"):
            await event.answer("Darkvion", reply_markup=markup)
        else:
            await event.answer_rich(rich_message, reply_markup=markup)
    elif isinstance(event, CallbackQuery):
        await event.answer()
        if isinstance(event.message, Message):
            await event.message.edit_text(
                rich_message=rich_message
            )
    await state.clear()
