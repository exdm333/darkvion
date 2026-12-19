from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from ...core import settings

panel_router = Router(name="admin_panel")


@panel_router.message(Command("admin"), F.chat.type == "private", F.from_user.id == settings.OWNER_ID)
async def open_panel(message: Message) -> None:
    if not settings.ADMIN_WEBAPP_URL:
        await message.answer("Укажите ADMIN_WEBAPP_URL в настройках бота.")
        return
    button = InlineKeyboardButton(
        text="Открыть панель",
        web_app=WebAppInfo(url=settings.ADMIN_WEBAPP_URL),
    )
    await message.answer("Darkvion · Пользователи", reply_markup=InlineKeyboardMarkup(
        inline_keyboard=[[button]]
    ))
