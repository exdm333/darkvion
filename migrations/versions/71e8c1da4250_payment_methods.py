"""Editable checkout options for Stars and CryptoBot."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "71e8c1da4250"
down_revision = "23cad8b6a51e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payment_methods",
        sa.Column("provider", sa.String(12), primary_key=True),
        sa.Column("options", JSONB, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("payment_methods")
