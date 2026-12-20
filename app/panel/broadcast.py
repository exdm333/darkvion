"""One owner-controlled broadcast per panel process."""
import asyncio
import html
import json
import logging
import re
import secrets
from time import monotonic
from urllib.parse import urlsplit

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from aiohttp import web
from sqlalchemy import func, or_, select

from ..core import settings
from ..database.models import Payment, User
from ..database.session import async_session
from ..premium import PLANS

logger = logging.getLogger(__name__)
MAX_PHOTO = 8 * 1024 * 1024
TAGS = re.compile(r'(</?(?:b|i|u|s|code|pre|blockquote|tg-spoiler)>)')


def format_text(value, photo):
    """Allow simple Telegram formatting only. All other markup is literal text."""
    if not isinstance(value, str):
        raise ValueError
    stack, output, plain = [], [], []
    for part in TAGS.split(value.strip()):
        if not TAGS.fullmatch(part):
            output.append(html.escape(part, quote=False))
            plain.append(part)
        elif part.startswith('</'):
            if not stack or stack.pop() != part[2:-1]:
                raise ValueError
            output.append(part)
        else:
            tag = part[1:-1]
            if tag in stack or (stack and ({tag, *stack} & {'code', 'pre'})):
                raise ValueError
            stack.append(tag)
            output.append(part)
    text = ''.join(plain)
    if stack or (not text.strip() and (not photo or value.strip())) or len(text) > (1024 if photo else 4096):
        raise ValueError
    return ''.join(output)


def keyboard(buttons):
    if not isinstance(buttons, list) or len(buttons) > 6:
        raise ValueError
    rows = []
    for item in buttons:
        if not isinstance(item, dict):
            raise ValueError
        label, url = item.get('label'), item.get('url')
        if not isinstance(label, str) or not label.strip() or len(label) > 64:
            raise ValueError
        if not isinstance(url, str) or len(url) > 1024 or re.search(r'[\s\\\x00-\x1f]', url):
            raise ValueError
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None:
            raise ValueError
        rows.append([InlineKeyboardButton(text=label.strip(), url=url)])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


def audience(group):
    team = or_(User.role.in_(['owner', 'admin']), User.telegram_id == settings.OWNER_ID)
    active = select(Payment.id).where(
        Payment.telegram_id == User.telegram_id, Payment.refunded_at.is_(None),
        Payment.starts_at <= func.now(), Payment.ends_at > func.now())
    filters = {
        'all': True, 'team': team, 'users': ~team, 'today': User.created_at >= func.current_date(),
        'premium': active.exists(), 'free': ~active.exists(),
        'ru': User.language_code.startswith('ru'), 'en': User.language_code.startswith('en'),
        **{plan: active.where(Payment.plan == plan).exists() for plan in PLANS},
    }
    if group not in filters:
        raise ValueError
    return select(User.telegram_id).where(~User.is_blocked, filters[group]).order_by(User.id)


async def send(bot, uid, text, photo, markup):
    options = dict(chat_id=uid, parse_mode='HTML', reply_markup=markup)
    if photo:
        message = await bot.send_photo(photo=photo, caption=text or None, **options)
        return message.photo[-1].file_id
    await bot.send_message(text=text, disable_web_page_preview=True, **options)


class Broadcast:
    def __init__(self):
        self.task = None
        self.progress = {'state': 'idle', 'total': 0, 'sent': 0, 'failed': 0}
        self.stop = asyncio.Event()
        self.pending = None
        self.expiry = None

    def discard(self):
        self.pending = None
        if self.expiry:
            self.expiry.cancel()

    async def run(self, recipients, text, photo, markup):
        stats = self.progress
        try:
            async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
                for uid in recipients:
                    if self.stop.is_set():
                        break
                    try:
                        try:
                            photo = await send(bot, uid, text, photo, markup)
                        except TelegramRetryAfter as exc:
                            try:
                                await asyncio.wait_for(self.stop.wait(), exc.retry_after + 1)
                                break
                            except TimeoutError:
                                pass
                            photo = await send(bot, uid, text, photo, markup)
                        stats['sent'] += 1
                    except (TelegramAPIError, TimeoutError, OSError):
                        stats['failed'] += 1
                    await asyncio.sleep(.06)
            stats['state'] = 'done' if stats['sent'] + stats['failed'] == stats['total'] else 'stopped'
        except Exception:
            logger.exception('Broadcast worker failed')
            stats['state'] = 'error'

    async def prepare(self, request):
        if request.content_type != 'multipart/form-data':
            raise web.HTTPBadRequest()
        form = await request.clone(client_max_size=MAX_PHOTO + 65536).post()
        photo = None
        upload = form.get('photo')
        if upload:
            try:
                raw = upload.file.read(MAX_PHOTO + 1)
            finally:
                upload.file.close()
            if len(raw) > MAX_PHOTO or not raw.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')):
                raise ValueError
            photo = BufferedInputFile(raw, filename='image.png' if raw.startswith(b'\x89') else 'image.jpg')
        text = format_text(form.get('text'), photo)
        markup = keyboard(json.loads(form.get('buttons', '[]')))
        group = form.get('group')
        stmt = audience(group)
        if request.match_info['action'] == 'test':
            try:
                async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
                    await send(bot, settings.OWNER_ID, text, photo, markup)
            except (TelegramAPIError, TimeoutError, OSError):
                raise web.HTTPBadGateway() from None
            return {'ok': True}
        async with async_session() as session:
            recipients = list(await session.scalars(stmt))
        self.discard()
        if not recipients:
            return {'total': 0}
        token = secrets.token_urlsafe(24)
        self.pending = (token, monotonic()+120, group, recipients, text, photo, markup)
        self.expiry = asyncio.get_running_loop().call_later(120, self.discard)
        return {'total': len(recipients), 'token': token}

    async def action(self, request):
        action = request.match_info['action']
        running = self.task is not None and not self.task.done()
        if action == 'stop':
            if running:
                self.stop.set()
                self.progress['state'] = 'stopping'
            return self.progress
        if running:
            raise web.HTTPConflict()
        if action in ('test', 'prepare'):
            return await self.prepare(request)
        token = request.headers.get('X-Broadcast-Token')
        if not self.pending or self.pending[0] != token or self.pending[1] < monotonic():
            raise web.HTTPConflict()
        _, _, group, recipients, text, photo, markup = self.pending
        self.discard()
        self.stop.clear()
        self.progress = {'state': 'running', 'group': group, 'total': len(recipients), 'sent': 0, 'failed': 0}
        self.task = asyncio.create_task(self.run(recipients, text, photo, markup))
        return self.progress

    async def close(self, app):
        self.discard()
        self.stop.set()
        if self.task:
            await self.task


def setup_broadcast(app, authorize):
    job = Broadcast()

    async def handle(request):
        authorize(request.headers.get('X-Telegram-Init-Data', ''))
        try:
            data = job.progress if request.method in ('GET', 'HEAD') else await job.action(request)
        except (ValueError, TypeError, AttributeError):
            raise web.HTTPBadRequest() from None
        return web.json_response(data, headers={'Cache-Control': 'private, no-store'})

    app.router.add_get('/api/broadcast', handle)
    app.router.add_post('/api/broadcast/{action:test|prepare|start|stop}', handle)
    app.on_shutdown.append(job.close)
