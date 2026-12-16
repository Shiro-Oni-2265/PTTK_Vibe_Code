"""Add received_at to return_requests and updated_at to reviews.

Revision ID: f8b2c4d6e901
Revises: e7a91b3c4d5f
Create Date: 2026-12-16 15:50:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f8b2c4d6e901"
down_revision: Union[str, None] = "e7a91b3c4d5f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    rr_cols = {c["name"] for c in inspector.get_columns("return_requests")}
    if "received_at" not in rr_cols:
        op.add_column("return_requests", sa.Column("received_at", sa.DateTime(timezone=True), nullable=True))

    rev_cols = {c["name"] for c in inspector.get_columns("reviews")}
    if "updated_at" not in rev_cols:
        op.add_column("reviews", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    rev_cols = {c["name"] for c in inspector.get_columns("reviews")}
    if "updated_at" in rev_cols:
        with op.batch_alter_table("reviews") as batch_op:
            batch_op.drop_column("updated_at")

    rr_cols = {c["name"] for c in inspector.get_columns("return_requests")}
    if "received_at" in rr_cols:
        with op.batch_alter_table("return_requests") as batch_op:
            batch_op.drop_column("received_at")
