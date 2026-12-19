"""Premium orders and access periods."""
from alembic import op
import sqlalchemy as sa

revision = "71e502348acf"
down_revision = "2d41bb981ecd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("telegram_id", sa.BigInteger, sa.ForeignKey("users.telegram_id"), nullable=False),
        sa.Column("reference", sa.String(48), nullable=False, unique=True),
        sa.Column("plan", sa.String(12), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),
        sa.Column("invoice_id", sa.BigInteger, unique=True),
        sa.Column("charge", sa.String(256), unique=True),
        *(sa.Column(key, sa.DateTime(timezone=True)) for key in
          ("reserved_at", "starts_at", "ends_at", "refunded_at")),
        *(sa.Column(key, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
          for key in ("created_at", "updated_at")),
    )
    op.create_index("ix_payments_telegram_id", "payments", ["telegram_id"])


def downgrade() -> None:
    op.drop_table("payments")
