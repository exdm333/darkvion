from decimal import Decimal
from datetime import datetime

from sqlalchemy import Numeric, Column, Table, BigInteger, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Payment(Base):
    __tablename__ = "payments"

    telegram_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    reference: Mapped[str] = mapped_column(String(48), unique=True)
    plan: Mapped[str] = mapped_column(String(12))
    currency: Mapped[str] = mapped_column(String(8))
    amount: Mapped[Decimal] = mapped_column(Numeric(24, 8))
    promo_id: Mapped[int | None] = mapped_column(ForeignKey("promos.id"), index=True)
    invoice_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    charge: Mapped[str | None] = mapped_column(String(256), unique=True)
    reserved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


methods = Table(
    "payment_methods", Base.metadata,
    Column("provider", String(12), primary_key=True),
    Column("options", JSONB, nullable=False),
)
