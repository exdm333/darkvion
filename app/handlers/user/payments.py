from aiogram import F, Router

from ...services.telegram_stars_pay import checkout, paid, refunded

payments_router = Router(name="payments")
payments_router.pre_checkout_query.register(checkout)
payments_router.message.register(paid, F.successful_payment)
payments_router.message.register(refunded, F.refunded_payment)
