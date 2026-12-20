"""Preserve crypto invoice amounts down to a satoshi."""
from alembic import op
import sqlalchemy as sa

revision = "469ec03d960e"
down_revision = "1f28ca52e8cb"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("payments", "amount", type_=sa.Numeric(24, 8))


def downgrade():
    if op.get_bind().scalar(sa.text(
            "SELECT EXISTS(SELECT 1 FROM payments WHERE amount <> trunc(amount, 2) OR amount >= 1e12)")):
        raise RuntimeError("Cannot discard crypto payment precision")
    op.alter_column("payments", "amount", type_=sa.Numeric(14, 2))
