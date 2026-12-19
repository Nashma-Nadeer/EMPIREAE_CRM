"""add token_sha256 to refresh_tokens

Revision ID: 4a7b2c3d5e6f
Revises: 38c3ee2fc428
Create Date: 2026-12-18 11:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a7b2c3d5e6f'
down_revision: Union[str, Sequence[str], None] = '1e69e544e1dc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'refresh_tokens',
        sa.Column(
            'token_sha256',
            sa.String(length=64),
            unique=True,
            nullable=True,
            index=True
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('refresh_tokens', 'token_sha256')
