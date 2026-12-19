"""Private WebApp notification history."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '2bde35f818ff'
down_revision = 'ab41d80332ec'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'notifications',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('telegram_id', sa.BigInteger(), sa.ForeignKey('users.telegram_id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(16), nullable=False),
        sa.Column('sender', JSONB(), nullable=False),
        sa.Column('versions', JSONB(), nullable=False),
        sa.Column('media', sa.LargeBinary()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_notifications_owner_id', 'notifications', ['telegram_id', 'id'])


def downgrade() -> None:
    op.drop_table('notifications')
