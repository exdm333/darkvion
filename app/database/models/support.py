from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Index, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class SupportMessage(Base):
    __tablename__ = "support_messages"
    __table_args__ = (
        UniqueConstraint("telegram_id", "client_id", name="uq_support_sender_client"),
        Index("ix_support_sender_id", "telegram_id", "id"),
        Index("ix_support_pending", "next_notification_at", "id",
              postgresql_where=text("notified_at IS NULL AND notification_attempts < 5")),
    )

    telegram_id: Mapped[int] = mapped_column(BigInteger)
    client_id: Mapped[UUID] = mapped_column()
    body: Mapped[str] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notification_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    next_notification_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
