import asyncio
import random
import re

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import Message, MessageEntity
from aiogram_i18n import I18nContext

from .base import BaseCommand, CommandContext, CommandError
from .flag import TO_BOT


FORMATS = ('bold', 'italic', 'underline')
STYLES = ('kawaii', 'tsundere', 'yandere')
MODES = (*FORMATS, 'monospace', 'leet', *STYLES)

EN = "`qwertyuiop[]asdfghjkl;'zxcvbnm,./~QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>?"
RU = "ёйцукенгшщзхъфывапролджэячсмитьбю.ЁЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ,"
TO_RU = str.maketrans(EN, RU)
TO_EN = str.maketrans(RU, EN)
LEET = str.maketrans('aAeEiIoOsStTbBаАеЕоОсСтТзЗчЧ', '44331100557788443300$$773344')


def switch_layout(text: str) -> str:
    reverse = len(re.findall('[а-яА-ЯёЁ]', text)) > len(re.findall('[a-zA-Z]', text))
    return text.translate(TO_EN if reverse else TO_RU)


class ModeCommand(BaseCommand):
    private_status = True

    def __init__(self, mode: str) -> None:
        self.name = mode
        self.description = 'cmd-' + mode + '-desc'

    async def execute(self, ctx: CommandContext) -> str:
        if ctx.args:
            raise CommandError('cmd-mode-args', command=ctx.prefix + self.name)
        conflicts = set()
        if self.name in STYLES:
            conflicts.update(STYLES)
        elif self.name == 'monospace':
            conflicts.update(FORMATS)
        elif self.name in FORMATS:
            conflicts.add('monospace')
        enabled = await ctx.user_repo.toggle_text_mode(ctx.owner['id'], self.name, conflicts)
        return ctx.i18n('cmd-mode-on' if enabled else 'cmd-mode-off', mode=self.name)


class SwitchCommand(BaseCommand):
    name = 'switch'
    description = 'cmd-switch-desc'

    async def execute(self, ctx: CommandContext) -> str | None:
        target = ctx.event.reply_to_message
        if ctx.args or not target or not target.text or target.chat.id != ctx.event.chat.id:
            raise CommandError('cmd-switch-reply')
        text = switch_layout(target.text)
        if text == target.text:
            raise CommandError('cmd-switch-same')
        if TO_BOT not in ctx.flags and target.from_user and target.from_user.id == ctx.owner['id']:
            try:
                await ctx.bot.edit_message_text(
                    business_connection_id=ctx.event.business_connection_id,
                    chat_id=target.chat.id, message_id=target.message_id,
                    text=text, parse_mode=None, entities=target.entities
                )
                return None
            except TelegramAPIError:
                pass
        ctx.flags.add(TO_BOT)
        return text


class TypeCommand(BaseCommand):
    name = 'type'
    usage = 'type Hello'
    description = 'cmd-type-desc'
    args_required = True

    async def execute(self, ctx: CommandContext) -> str:
        if TO_BOT in ctx.flags:
            return ctx.args
        # Release the filter's read transaction while the animation is running.
        await ctx.user_repo.session.commit()
        for index in range(1, len(ctx.args)):
            if ctx.args[index - 1].isspace():
                continue
            try:
                await ctx.bot.edit_message_text(
                    business_connection_id=ctx.event.business_connection_id,
                    chat_id=ctx.event.chat.id, message_id=ctx.event.message_id,
                    text=ctx.args[:index], parse_mode=None
                )
            except TelegramRetryAfter as error:
                await asyncio.sleep(error.retry_after)
                break
            except TelegramAPIError:
                break
            await asyncio.sleep(0.35)
        # The regular result handler delivers and archives the final frame.
        return ctx.args


PHRASES = {
    'привет': 'hello', 'здравствуй': 'hello', 'hi': 'hello', 'hello': 'hello',
    'как дела': 'how', 'как ты': 'how', 'how are you': 'how',
    'спасибо': 'thanks', 'thanks': 'thanks', 'thank you': 'thanks',
    'пока': 'bye', 'до встречи': 'bye', 'bye': 'bye', 'goodbye': 'bye',
}


def stylize(text: str, style: str, i18n: I18nContext, entities: list[MessageEntity]) -> str:
    phrase = PHRASES.get(text.strip().rstrip('?!.,…').casefold())
    if not entities and phrase and style != 'kawaii':
        return i18n(f'cmd-{style}-{phrase}')
    variant = random.randint(1, 3)
    prefix = ''
    if style != 'kawaii' and not entities:
        prefix = i18n(f'cmd-{style}-intro-{variant}') + ' '
    suffix = i18n(f'cmd-{style}-{variant}')
    result = f'{prefix}{text} {suffix}'
    return result if len(result) <= 4096 else text


def transform(event: Message, modes: set[str], i18n: I18nContext) -> tuple[str, list[MessageEntity]]:
    text = event.text
    entities = list(event.entities or [])
    for style in STYLES:
        if style in modes:
            text = stylize(text, style, i18n, entities)
            break
    if 'leet' in modes:
        # Keep links, mentions and code intact. Leet substitutions preserve UTF-16 lengths.
        raw = text.encode('utf-16-le')
        data = bytearray(text.translate(LEET).encode('utf-16-le'))
        for part in entities:
            if part.type not in (*FORMATS, 'strikethrough', 'spoiler'):
                start, end = 2 * part.offset, 2 * (part.offset + part.length)
                data[start:end] = raw[start:end]
        text = data.decode('utf-16-le')
    length = len(text.rstrip().encode('utf-16-le')) // 2
    if length and 'monospace' in modes and not entities:
        entities.append(MessageEntity(type='code', offset=0, length=length))
    elif length and not any(e.type in ('code', 'pre') for e in entities):
        for kind in FORMATS:
            if kind in modes:
                entities = [e for e in entities if e.type != kind]
                entities.insert(0, MessageEntity(type=kind, offset=0, length=length))
    return text, entities


async def apply_modes(event: Message, bot: Bot, modes: list[str], i18n: I18nContext) -> Message:
    text, entities = transform(event, set(modes), i18n)
    if text == event.text and entities == (event.entities or []):
        return event
    try:
        edited = await bot.edit_message_text(
            business_connection_id=event.business_connection_id,
            chat_id=event.chat.id, message_id=event.message_id,
            text=text, entities=entities, parse_mode=None
        )
    except TelegramAPIError:
        return event
    return edited if isinstance(edited, Message) else event.model_copy(update={'text': text, 'entities': entities})
