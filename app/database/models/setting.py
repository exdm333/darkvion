from sqlalchemy import (
    BigInteger, String, Boolean, false
)
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Setting(Base):
    __tablename__ = 'settings'

    maintenance_mode: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False
    )

    def __repr__(self):
        return f'<{self.__class__.__name__}(id={self.id})>'