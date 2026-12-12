"""add google oauth columns on users

Revision ID: 9c1f4a8e2d10
Revises: 2b4a84b96283
Create Date: 2026-12-12 12:12:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c1f4a8e2d10"
down_revision: Union[str, Sequence[str], None] = "2b4a84b96283"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("auth_provider", sa.String(length=32), server_default="local", nullable=False)
        )
        batch_op.add_column(sa.Column("google_sub", sa.String(length=255), nullable=True))
        batch_op.alter_column(
            "hashed_password",
            existing_type=sa.String(length=255),
            nullable=True,
        )
        batch_op.create_index(batch_op.f("ix_users_google_sub"), ["google_sub"], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("UPDATE users SET hashed_password = '' WHERE hashed_password IS NULL")
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_google_sub"))
        batch_op.alter_column(
            "hashed_password",
            existing_type=sa.String(length=255),
            nullable=False,
        )
        batch_op.drop_column("google_sub")
        batch_op.drop_column("auth_provider")
