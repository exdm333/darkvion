from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Promo(Base):
    __tablename__ = "promos"

    code: Mapped[str] = mapped_column(String(32), unique=True)
    plan: Mapped[str | None] = mapped_column(String(12))
    days: Mapped[int | None]
    percent: Mapped[int | None]
    uses: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    enabled: Mapped[bool] = mapped_column(default=True)


class Mirror(Base):
    __tablename__ = "mirrors"

    owner: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), unique=True)
    bot_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    username: Mapped[str] = mapped_column(String(64))
    encrypted: Mapped[str] = mapped_column(String(512))
    enabled: Mapped[bool] = mapped_column(default=True)
    state: Mapped[str] = mapped_column(String(20), default="starting")
    heartbeat: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
