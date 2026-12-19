
"""add active status to roles

Revision ID: fc6bb15e5909
Revises: 2de8d4fdd96f
Create Date: 2026-12-17 16:07:40.837070
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = 'fc6bb15e5909'
down_revision: Union[str, Sequence[str], None] = '2de8d4fdd96f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Add the column and set existing roles to active
    op.add_column(
        'roles',
        sa.Column(
            'is_active',
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False
        )
    )

    # Remove the temporary database default
    op.alter_column(
        'roles',
        'is_active',
        server_default=None
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_column('roles', 'is_active')
