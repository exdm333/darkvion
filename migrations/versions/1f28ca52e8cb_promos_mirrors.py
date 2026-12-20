"""Promotional subscriptions, discounted orders and public mirror bots."""
from alembic import op
import sqlalchemy as sa

revision = "1f28ca52e8cb"
down_revision = "71e8c1da4250"
branch_labels = None
depends_on = None


def timestamps():
    return [sa.Column(k, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
            for k in ("created_at", "updated_at")]


def upgrade():
    op.create_table("promos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("plan", sa.String(12)),
        sa.Column("days", sa.Integer),
        sa.Column("percent", sa.Integer),
        sa.Column("uses", sa.Integer, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False), *timestamps())
    op.add_column("payments", sa.Column("promo_id", sa.Integer, sa.ForeignKey("promos.id")))
    op.create_index("ix_payments_promo_id", "payments", ["promo_id"])
    op.alter_column("payments", "amount", type_=sa.Numeric(14, 2))
    op.create_table("mirrors",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner", sa.BigInteger, sa.ForeignKey("users.telegram_id"), nullable=False, unique=True),
        sa.Column("bot_id", sa.BigInteger, nullable=False, unique=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("encrypted", sa.String(512), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("heartbeat", sa.DateTime(timezone=True)), *timestamps())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM payments WHERE amount <> trunc(amount)")):
        raise RuntimeError("Cannot truncate fractional USDT payments")
    op.drop_table("mirrors")
    op.alter_column("payments", "amount", type_=sa.Integer)
    op.drop_column("payments", "promo_id")
    op.drop_table("promos")
