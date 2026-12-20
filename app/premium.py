from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .database.models import Payment, User

PLANS = {
    "Plus": {"stars": 99, "rub": 199, "usdt": 2, "days": 7},
    "Pro": {"stars": 199, "rub": 399, "usdt": 4, "days": 30},
    "Ultra": {"stars": 349, "rub": 699, "usdt": 7, "days": 90},
}
PERIOD = timedelta(days=30)


def order(uid: int, plan: str, currency: str) -> Payment:
    price = PLANS[plan][{"XTR": "stars", "USDT": "usdt"}[currency]]
    return Payment(telegram_id=uid, plan=plan, currency=currency,
                   amount=price, reference=token_urlsafe(24))


async def find_order(session: AsyncSession, reference: str) -> Payment | None:
    return await session.scalar(select(Payment).where(
        Payment.reference == reference).with_for_update())


def matches(payment: Payment | None, uid: int, currency: str, amount: int) -> bool:
    return (payment is not None and payment.telegram_id == uid
            and payment.currency == currency and payment.amount == amount
            and not payment.charge and not payment.refunded_at)


async def activate(session: AsyncSession, payment: Payment, charge: str, duration: timedelta = PERIOD) -> None:
    # Serialize purchases across both providers, including simultaneous payments.
    uid = payment.telegram_id
    await session.scalar(select(User.id).where(User.telegram_id == uid).with_for_update())
    last = await session.scalar(select(func.max(Payment.ends_at)).where(
        Payment.telegram_id == uid, Payment.refunded_at.is_(None)))
    now = datetime.now(timezone.utc)
    payment.charge = charge
    payment.starts_at = max(last or now, now)
    payment.ends_at = payment.starts_at + duration


async def subscriptions(session: AsyncSession, uid: int) -> list[Payment]:
    return list(await session.scalars(select(Payment).where(
        Payment.telegram_id == uid, Payment.refunded_at.is_(None),
        Payment.ends_at > func.now()).order_by(Payment.starts_at)))
