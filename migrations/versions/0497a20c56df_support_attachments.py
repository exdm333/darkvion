"""Private attachments for support requests and replies."""
from alembic import op
import sqlalchemy as sa

revision = "0497a20c56df"
down_revision = "91d493fd4a71"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "support_attachments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("support_messages.id"), nullable=False),
        sa.Column("reply_id", sa.Integer(), sa.ForeignKey("support_replies.id")),
        sa.Column("sender_id", sa.BigInteger()),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("mime", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_support_files_message", "support_attachments", ["ticket_id", "reply_id"])
    op.create_index("ix_support_files_sender", "support_attachments", ["sender_id", "created_at"])


def downgrade():
    op.drop_table("support_attachments")
