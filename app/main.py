from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from aiogram_i18n import I18nMiddleware
from aiogram_i18n.cores import FluentRuntimeCore

from pathlib import Path

from .core import settings, setup_logger
from .utils import set_commands
from .services.mirrors import manage_workers
from .middlewares import (
    DIMiddleware,
    I18nManager
)
from .database import async_session
from .database.session import engine
from .cache import redis
from .commands import build_command_registry
from .handlers.routers import all_routers

import asyncio
import logging


logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    await set_commands(bot)
    try:
        await bot.send_message(
            chat_id=settings.OWNER_ID,
            text='<b>Bot started.</b>'
        )
    except Exception as e:
        logger.warning(f'Startup notify failed: {e}')
    logger.info('Bot started.')


async def on_shutdown(bot: Bot) -> None:
    await bot.session.close()
    await engine.dispose()
    await redis.aclose()


async def main() -> None:
    setup_logger()
    bot = Bot(
        token=settings.BOT_TOKEN.get_secret_value(),
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True
        )
    )
    # No handlers use FSM state. Avoid a Redis round trip before every update.
    dp = Dispatcher(disable_fsm=True)
    dp['command_registry'] = build_command_registry()
    dp.update.outer_middleware(DIMiddleware(async_session))
    i18n = I18nMiddleware(
        core=FluentRuntimeCore(
            path=Path(__file__).parents[0] / 'locales' / '{locale}',
            default_locale=settings.DEFAULT_LOCALE,
            locales_map={
                'ru-RU': 'ru',
                'en-US': 'en',
            }
        ),
        manager=I18nManager(default_locale=settings.DEFAULT_LOCALE),
    )
    i18n.setup(dp)
    dp.include_routers(*all_routers)
    dp.startup.register(on_startup)
    workers = None

    async def start_workers():
        nonlocal workers
        workers = asyncio.create_task(manage_workers(dp, bot.default))

    async def stop_workers():
        if workers:
            workers.cancel()
            await asyncio.gather(workers, return_exceptions=True)

    dp.startup.register(start_workers)
    dp.shutdown.register(stop_workers)
    dp.shutdown.register(dp['command_registry'].get('fake').close)
    dp.shutdown.register(on_shutdown)

    await bot.delete_webhook(drop_pending_updates=False)
    await dp.start_polling(bot)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.warning('Bot stopped.')
