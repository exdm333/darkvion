from sqlalchemy import BigInteger, ForeignKey, Index, LargeBinary, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Notification(Base):
    __tablename__ = 'notifications'
    __table_args__ = (
        Index('ix_notifications_owner_id', 'telegram_id', 'id'),
        Index('ix_notifications_recent', 'telegram_id', 'updated_at', 'id'),
        UniqueConstraint('edited_message_id', name='uq_notifications_edited_message'),
    )

    edited_message_id: Mapped[int | None] = mapped_column(ForeignKey('messages.id', ondelete='SET NULL'))
    notice_id: Mapped[int | None] = mapped_column(BigInteger)

    telegram_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey('users.telegram_id', ondelete='CASCADE')
    )
    kind: Mapped[str] = mapped_column(String(16))
    sender: Mapped[dict] = mapped_column(JSONB)
    versions: Mapped[list] = mapped_column(JSONB, deferred=True)
    media: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
