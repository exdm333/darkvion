"""Replies to existing support tickets and their Telegram delivery queue."""
from alembic import op
import sqlalchemy as sa

revision = "91d493fd4a71"
down_revision = "57bd1da9fc12"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "support_replies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("support_messages.id"), nullable=False),
        sa.Column("from_admin", sa.Boolean(), nullable=False),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("notified_at", sa.DateTime(timezone=True)),
        sa.Column("notification_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_notification_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("ticket_id", "from_admin", "client_id", name="uq_support_reply_client"),
    )
    op.create_index("ix_support_reply_ticket", "support_replies", ["ticket_id", "id"])
    op.create_index(
        "ix_support_reply_pending", "support_replies", ["next_notification_at", "id"],
        postgresql_where=sa.text("notified_at IS NULL AND notification_attempts < 5"),
    )


def downgrade():
    op.drop_table("support_replies")
