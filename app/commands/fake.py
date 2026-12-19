import asyncio
import logging
from math import ceil
from weakref import WeakValueDictionary

from aiogram import Bot
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramAPIError

from .base import BaseCommand, CommandContext, CommandError
from .flag import TO_BOT


logger = logging.getLogger(__name__)
ChatKey = tuple[str, int]

ACTIONS = {
    'typing': ChatAction.TYPING,
    'photo': ChatAction.UPLOAD_PHOTO,
    'video': ChatAction.UPLOAD_VIDEO,
    'voice': ChatAction.RECORD_VOICE,
    'audio': ChatAction.UPLOAD_VOICE,
    'file': ChatAction.UPLOAD_DOCUMENT,
    'document': ChatAction.UPLOAD_DOCUMENT,
    'sticker': ChatAction.CHOOSE_STICKER,
    'location': ChatAction.FIND_LOCATION,
    'round': ChatAction.RECORD_VIDEO_NOTE,
    'video_note': ChatAction.UPLOAD_VIDEO_NOTE,
    **{action.value: action for action in ChatAction},
}


def parse_action(args: str) -> tuple[ChatAction, int]:
    parts = args.lower().split()
    action = ChatAction.TYPING
    if parts and not parts[0].isdecimal():
        action = ACTIONS.get(parts.pop(0))
        if action is None:
            raise CommandError('cmd-fake-type')
    if not parts:
        return action, 10
    if len(parts) != 1 or not parts[0].isdecimal() or len(parts[0]) > 3:
        raise CommandError('cmd-fake-duration')
    seconds = int(parts[0])
    if not 1 <= seconds <= 300:
        raise CommandError('cmd-fake-duration')
    return action, seconds


class FakeCommand(BaseCommand):
    name = 'fake'
    usage = 'fake [type] [1-300]'
    description = 'cmd-fake-desc'

    def __init__(self) -> None:
        self.tasks: dict[ChatKey, asyncio.Task] = {}
        self.locks: WeakValueDictionary[ChatKey, asyncio.Lock] = WeakValueDictionary()

    async def close(self) -> None:
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def execute(self, ctx: CommandContext) -> str | None:
        key = (ctx.event.business_connection_id, ctx.event.chat.id)
        stop = ctx.args.strip().lower() == 'stop'
        if not stop:
            action, seconds = parse_action(ctx.args)

        # Serialize starts in one conversation without blocking other chats.
        async with self.locks.setdefault(key, asyncio.Lock()):
            previous = self.tasks.pop(key, None)
            if previous:
                previous.cancel()
                await asyncio.gather(previous, return_exceptions=True)
            if stop:
                return ctx.i18n('cmd-fake-stopped') if TO_BOT in ctx.flags else None

            try:
                await self._send(ctx.bot, key, action)
            except TelegramAPIError:
                raise CommandError('cmd-fake-failed') from None
            if seconds > 5:
                task = asyncio.create_task(self._refresh(ctx.bot, key, action, seconds))
                self.tasks[key] = task
                task.add_done_callback(lambda done: self._finished(key, done))

        if TO_BOT in ctx.flags:
            return ctx.i18n('cmd-fake-started', action=action.value, seconds=str(seconds))
        return None

    def _finished(self, key: ChatKey, task: asyncio.Task) -> None:
        if self.tasks.get(key) is task:
            del self.tasks[key]
        if not task.cancelled() and (error := task.exception()):
            logger.warning('Chat action refresh stopped: %s', type(error).__name__)

    @staticmethod
    async def _send(bot: Bot, key: ChatKey, action: ChatAction) -> None:
        await bot.send_chat_action(business_connection_id=key[0], chat_id=key[1], action=action)

    async def _refresh(self, bot: Bot, key: ChatKey, action: ChatAction, seconds: int) -> None:
        # Telegram keeps each update for up to five seconds. Space renewals
        # at most four seconds apart, ending five seconds before the deadline.
        loop = asyncio.get_running_loop()
        start = loop.time()
        span = seconds - 5
        count = ceil(span / 4)
        for i in range(1, count + 1):
            target = start + span * i / count
            if target < loop.time():
                continue
            await asyncio.sleep(target - loop.time())
            if loop.time() >= start + seconds:
                return
            await self._send(bot, key, action)
