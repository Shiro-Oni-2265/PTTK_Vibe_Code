"""Store return instructions and tracking without changing existing requests."""
from alembic import op
import sqlalchemy as sa

revision = "21f01a31853a"
down_revision = "1bc58a66c159"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("return_requests", sa.Column("instructions", sa.Text(), nullable=True))
    op.add_column("return_requests", sa.Column("tracking", sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table("return_requests") as batch:
        batch.drop_column("tracking")
        batch.drop_column("instructions")
