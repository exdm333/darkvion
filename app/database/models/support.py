from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, LargeBinary, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class SupportDelivery:
    client_id: Mapped[UUID] = mapped_column()
    body: Mapped[str] = mapped_column(Text)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notification_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    next_notification_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SupportMessage(SupportDelivery, Base):
    """The original request is the first message of the ticket."""
    __tablename__ = "support_messages"
    __table_args__ = (
        UniqueConstraint("telegram_id", "client_id", name="uq_support_sender_client"),
        Index("ix_support_sender_id", "telegram_id", "id"),
        Index("ix_support_pending", "next_notification_at", "id",
              postgresql_where=text("notified_at IS NULL AND notification_attempts < 5")),
    )

    telegram_id: Mapped[int] = mapped_column(BigInteger)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SupportReply(SupportDelivery, Base):
    __tablename__ = "support_replies"
    __table_args__ = (
        UniqueConstraint("ticket_id", "from_admin", "client_id", name="uq_support_reply_client"),
        Index("ix_support_reply_ticket", "ticket_id", "id"),
        Index("ix_support_reply_pending", "next_notification_at", "id",
              postgresql_where=text("notified_at IS NULL AND notification_attempts < 5")),
    )

    ticket_id: Mapped[int] = mapped_column(ForeignKey("support_messages.id"))
    from_admin: Mapped[bool]


class SupportAttachment(Base):
    __tablename__ = "support_attachments"
    __table_args__ = (
        Index("ix_support_files_message", "ticket_id", "reply_id"),
        Index("ix_support_files_sender", "sender_id", "created_at"),
    )

    ticket_id: Mapped[int] = mapped_column(ForeignKey("support_messages.id"))
    # A null reply belongs to the opening message.
    reply_id: Mapped[int | None] = mapped_column(ForeignKey("support_replies.id"))
    sender_id: Mapped[int | None] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(160))
    mime: Mapped[str] = mapped_column(String(64))
    size: Mapped[int]
    digest: Mapped[str] = mapped_column(String(64))
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
