"""One edit history per stored message, keeping old notification links valid."""
import sqlalchemy as sa
from alembic import op

revision = '23cad8b6a51e'
down_revision = '2bde35f818ff'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Old snapshots have no reliable message ID. Leave them unlinked.
    op.add_column('notifications', sa.Column(
        'edited_message_id', sa.Integer(), sa.ForeignKey('messages.id', ondelete='SET NULL')
    ))
    op.create_unique_constraint('uq_notifications_edited_message', 'notifications', ['edited_message_id'])
    op.add_column('notifications', sa.Column('notice_id', sa.BigInteger()))
    op.create_index('ix_notifications_recent', 'notifications', ['telegram_id', 'updated_at', 'id'])


def downgrade() -> None:
    op.drop_index('ix_notifications_recent', table_name='notifications')
    op.drop_column('notifications', 'notice_id')
    op.drop_column('notifications', 'edited_message_id')
