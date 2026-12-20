"""Add private support messages and persistent Telegram notification retries."""
from alembic import op
import sqlalchemy as sa

revision = "0e6f4a1b9c20"
down_revision = "469ec03d960e"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "support_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("notified_at", sa.DateTime(timezone=True)),
        sa.Column("notification_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_notification_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("telegram_id", "client_id", name="uq_support_sender_client"),
    )
    op.create_index("ix_support_sender_id", "support_messages", ["telegram_id", "id"])
    op.create_index(
        "ix_support_pending", "support_messages", ["next_notification_at", "id"],
        postgresql_where=sa.text("notified_at IS NULL AND notification_attempts < 5"),
    )


def downgrade():
    op.drop_table("support_messages")
