from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import (
    BigInteger, String, Boolean, DateTime,
    Enum, text, true, false, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from ..base import Base

from datetime import datetime
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .message import Message


class User(Base):
    __tablename__ = 'users'

    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )
    first_name: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True
    )
    last_name: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True
    )
    username: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True
    )
    language_code: Mapped[str | None] = mapped_column(
        String(8),
        default='ru',
        server_default=text("'ru'"),
        nullable=False
    )
    text_modes: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    command_prefix: Mapped[str | None] = mapped_column(
        String(1),
        nullable=True
    )
    role: Mapped[str | None] = mapped_column(
        Enum('user', 'admin', 'owner', name='user_roles'),
        default='user',
        server_default=text("'user'"),
        nullable=False
    )
    messages: Mapped[list['Message']] = relationship(
        back_populates='user',
        cascade='all, delete-orphan'
    )
    notify_on_delete: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False
    )
    notify_on_edit: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False
    )
    is_blocked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False
    )
    last_activity: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint('telegram_id', name='uq_users_telegram_id'),
        Index('ix_users_username', 'username'),
        Index('ix_users_role', 'role'),
        Index('ix_users_is_blocked', 'is_blocked')
    )

    def __repr__(self):
        return f'<{self.__class__.__name__} (id={self.id} telegram_id={self.telegram_id} role={self.role})>'

class Automation(Base):
    """Telegram can send a connection before the owner has used /start."""
    __tablename__ = 'automation'
    __table_args__ = (UniqueConstraint('telegram_id', 'bot_id', name='uq_automation_user_bot'),)

    telegram_id: Mapped[int] = mapped_column(BigInteger)
    bot_id: Mapped[int] = mapped_column(BigInteger)
    connection_id: Mapped[str]
    enabled: Mapped[bool]
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
