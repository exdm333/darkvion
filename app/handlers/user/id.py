from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...keyboards.inline.user import id_kb


id_router = Router(name='id')


@id_router.message(Command('id'))
async def cmd_id(
    event: Message,
    i18n: I18nContext
) -> None:
    user = event.from_user
    await event.answer(i18n(
        'id-text',
        telegram_id=str(user.id)
    ),
    reply_markup=id_kb(i18n, id=str(user.id)))