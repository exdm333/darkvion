from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message, PreCheckoutQuery
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core import settings
from ...database.models import User, Setting
from ...premium import activate, find_order, matches

payments_router = Router(name="payments")


@payments_router.pre_checkout_query()
async def checkout(query: PreCheckoutQuery, session: AsyncSession) -> None:
    payment = await find_order(session, query.invoice_payload)
    uid = query.from_user.id
    now = datetime.now(timezone.utc)
    if (query.currency != "XTR" or not matches(payment, uid, query.currency, query.total_amount)
            or payment.reserved_at or now - payment.created_at > timedelta(minutes=15)
            or (uid != settings.OWNER_ID and (
                await session.scalar(select(User.is_blocked).where(User.telegram_id == uid))
                or await session.scalar(select(Setting.maintenance_mode).limit(1))))):
        await query.answer(ok=False, error_message="Счёт недоступен. Создайте новый в Darkvion.")
        return
    payment.reserved_at = now
    await session.commit()
    await query.answer(ok=True)


@payments_router.message(F.successful_payment)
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


@payments_router.message(F.refunded_payment)
async def refunded(message: Message, session: AsyncSession) -> None:
    receipt = message.refunded_payment
    payment = await find_order(session, receipt.invoice_payload)
    if (payment and payment.currency == "XTR" and not payment.refunded_at
            and payment.charge == receipt.telegram_payment_charge_id):
        payment.refunded_at = datetime.now(timezone.utc)


@payments_router.message(Command("paysupport"), F.chat.type == "private")
async def support(message: Message) -> None:
    await message.answer(f'Поддержка по оплате · <a href="tg://user?id={settings.OWNER_ID}">'
                         'Связаться с администратором</a>\nУкажите дату платежа и тариф.')
