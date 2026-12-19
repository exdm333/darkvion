"""Store outgoing message modes per Telegram account."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = 'ab41d80332ec'
down_revision = '71e502348acf'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('text_modes', JSONB(), nullable=False,
                                    server_default=sa.text("'[]'::jsonb")))


def downgrade() -> None:
    op.drop_column('users', 'text_modes')
