from aiogram import Bot
from aiogram.types import BotCommandScopeAllPrivateChats, MenuButtonWebApp, WebAppInfo

from ..core import settings
from ..keyboards.inline.user import app_url


async def set_commands(bot: Bot) -> None:
    if not settings.ADMIN_WEBAPP_URL:
        return
    for language in ('ru', 'en', ''):
        await bot.delete_my_commands(language_code=language, scope=BotCommandScopeAllPrivateChats())
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(text='Darkvion', web_app=WebAppInfo(url=app_url()))
    )
