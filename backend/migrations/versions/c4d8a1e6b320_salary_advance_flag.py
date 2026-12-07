"""Record whether pocket money and food are an advance on salary.

Revision ID: c4d8a1e6b320
Revises: a91c4e2b7d10

The choice lives on the employment term. A payment sheet copies it when the sheet
is created, so a later edit does not change a month already opened (D35). Existing
rows stay additions, which is how those components were calculated before.
"""

import sqlalchemy as sa
from alembic import op

revision = "c4d8a1e6b320"
down_revision = "a91c4e2b7d10"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "employment_term",
        sa.Column("is_advance", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "payment_sheet_line",
        sa.Column("is_advance", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("payment_sheet_line", "is_advance")
    op.drop_column("employment_term", "is_advance")
