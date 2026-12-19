from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...core import settings
from ...services.telegram_stars_pay import checkout, paid, refunded

payments_router = Router(name="payments")
payments_router.pre_checkout_query.register(checkout)
payments_router.message.register(paid, F.successful_payment)
payments_router.message.register(refunded, F.refunded_payment)


@payments_router.message(Command("paysupport"), F.chat.type == "private")
async def support(message: Message, i18n: I18nContext) -> None:
    await message.answer(i18n("payment-support", owner=str(settings.OWNER_ID)))
