from urllib.parse import urlencode, urljoin

from aiogram import Bot
from aiogram.utils.deep_linking import create_startapp_link
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from ....core import settings
from ....services.mirrors import current_bot


def app_url(page: str = '') -> str:
    url = urljoin(settings.ADMIN_WEBAPP_URL, '/app')
    query = {'view': page} if page else {}
    if current_bot.get():
        query['mirror'] = current_bot.get()
    if query:
        url += '?' + urlencode(query)
    return url


def start_menu(i18n) -> InlineKeyboardMarkup:
    def link(label, page=''):
        return InlineKeyboardButton(text=i18n(label), web_app=WebAppInfo(url=app_url(page)))

    return InlineKeyboardMarkup(inline_keyboard=[
        [link('start-open')],
        [link('app-profile', 'profile'), link('start-commands', 'commands'), link('start-support', 'support')],
    ])


def app_button(label: str, page: str = '') -> InlineKeyboardMarkup:
    button = InlineKeyboardButton(text=label, web_app=WebAppInfo(url=app_url(page)))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def business_app_button(bot: Bot, label: str, page: str) -> InlineKeyboardMarkup:
    # Business messages only support URL buttons. Telegram resolves startapp
    # to the bot's Main Mini App for the person who taps it.
    url = await create_startapp_link(bot, page)
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, url=url)]])
