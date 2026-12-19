from ..core import settings
from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScopeAllPrivateChats


async def set_commands(bot: Bot) -> None:
    commands_ru = [
        BotCommand(command='start', description='🔄 Перезапустить бота'),
        BotCommand(command='profile', description='💼 Профиль'),
        BotCommand(command='help', description='📋 Помощь')
    ]
    commands_en = [
        BotCommand(command='start', description='🔄 Restart bot'),
        BotCommand(command='profile', description='💼 Profile'),
        BotCommand(command='help', description='📋 Help')
    ]
    if settings.ADMIN_WEBAPP_URL:
        commands_ru.insert(1, BotCommand(command="app", description="Открыть Darkvion"))
        commands_en.insert(1, BotCommand(command="app", description="Open Darkvion"))

    await bot.set_my_commands(commands=commands_ru, language_code='ru', scope=BotCommandScopeAllPrivateChats())
    await bot.set_my_commands(commands=commands_en, language_code='en', scope=BotCommandScopeAllPrivateChats())

    await bot.set_my_commands(commands=commands_en, scope=BotCommandScopeAllPrivateChats())