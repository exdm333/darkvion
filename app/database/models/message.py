from sqlalchemy import (
    BigInteger, String, Text, Index, ForeignKey, text
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .user import User



class Message(Base):
    __tablename__ = 'messages'

    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey('users.telegram_id', ondelete='CASCADE'),
        nullable=False
    )
    sender_data: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False
    )
    recipient_data: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False
    )

    telegram_message_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )
    content_type: Mapped[str] = mapped_column(
        String(64),
        default='unknown',
        server_default=text("'unknown'"),
        nullable=False
    )
    message_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )
    message_data: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False
    )
    user: Mapped['User'] = relationship(
        back_populates='messages'
    )

    __table_args__ = (
        Index('ix_messages_user_tgid', 'telegram_id', 'telegram_message_id'),
        Index('ix_messages_content_type', 'content_type'),
        Index('ix_messages_created_at', 'created_at')
    )

    def __repr__(self):
        return f'<{self.__class__.__name__} (id={self.id} message_id={self.telegram_message_id})>'