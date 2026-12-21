from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery
from aiogram_i18n import I18nContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .payment_methods import get_method
from ..core import settings
from ..database.models import Payment, User, Setting
from ..premium import activate, find_order, matches


async def stars_invoice(payment: Payment) -> str:
    title = f"Darkvion {payment.plan}"
    async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
        return await bot.create_invoice_link(
            title=title, description="Premium · 30 дней / 30 days",
            payload=payment.reference, currency="XTR", provider_token="",
            prices=[LabeledPrice(label=title, amount=int(payment.amount))],
        )


async def checkout(query: PreCheckoutQuery, session: AsyncSession, i18n: I18nContext) -> None:
    payment = await find_order(session, query.invoice_payload)
    uid = query.from_user.id
    now = datetime.now(timezone.utc)
    if (query.currency != "XTR" or not matches(payment, uid, query.currency, query.total_amount)
            or payment.reserved_at or now - payment.created_at > timedelta(minutes=15)
            or not (await get_method(session, "stars"))["enabled"]
            or (uid != settings.OWNER_ID and (
                await session.scalar(select(User.is_blocked).where(User.telegram_id == uid))
                or await session.scalar(select(Setting.maintenance_mode).limit(1))))):
        # Release the order lock before waiting for Telegram.
        await session.rollback()
        await query.answer(ok=False, error_message=i18n("payment-unavailable"))
        return
    payment.reserved_at = now
    await session.commit()
    await query.answer(ok=True)


async def paid(message: Message, session: AsyncSession) -> None:
    receipt = message.successful_payment
    payment = await find_order(session, receipt.invoice_payload)
    if receipt.currency != "XTR" or not matches(
            payment, message.from_user.id, receipt.currency, receipt.total_amount):
        return
    await activate(session, payment, receipt.telegram_payment_charge_id)
    await session.commit()
    await message.answer(f"Darkvion {payment.plan} · {payment.starts_at:%d.%m.%Y %H:%M} — "
                         f"{payment.ends_at:%d.%m.%Y %H:%M} UTC")


async def refunded(message: Message, session: AsyncSession) -> None:
    receipt = message.refunded_payment
    payment = await find_order(session, receipt.invoice_payload)
    if (payment and payment.currency == receipt.currency == "XTR" and not payment.refunded_at
            and payment.amount == receipt.total_amount and payment.charge == receipt.telegram_payment_charge_id):
        payment.refunded_at = datetime.now(timezone.utc)
