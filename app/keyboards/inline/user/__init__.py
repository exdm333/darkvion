from urllib.parse import urlencode, urljoin

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from ....core import settings


def app_url(page: str = '') -> str:
    url = urljoin(settings.ADMIN_WEBAPP_URL, '/app')
    if page:
        url += '?' + urlencode({'view': page})
    return url


def app_button(label: str, page: str = '', *, business: bool = False) -> InlineKeyboardMarkup:
    url = app_url(page)
    # Telegram doesn't allow web_app buttons on behalf of a Business account.
    button = (InlineKeyboardButton(text=label, url=url) if business else
              InlineKeyboardButton(text=label, web_app=WebAppInfo(url=url)))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])
