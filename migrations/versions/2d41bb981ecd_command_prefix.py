"""Add a per-user Business command prefix."""

from alembic import op
import sqlalchemy as sa


revision = '2d41bb981ecd'
down_revision = '5a49df92e27f'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('command_prefix', sa.String(1), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'command_prefix')
