"""Drop unpaid Shabbat minimum charges from open sheets.

Revision ID: a91c4e2b7d10
Revises: e8b1c4d27a90

A shortfall under the prorated Shabbat minimum is a note, not a payment (D27).
Closed sheets keep any historical adjustment. A minimum row that is already paid
stays, so recorded evidence is not deleted.
"""

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

import sqlalchemy as sa
from alembic import op

revision = "a91c4e2b7d10"
down_revision = "e8b1c4d27a90"
branch_labels = None
depends_on = None


def _round(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _table(name, metadata, connection):
    table = sa.Table(name, metadata, autoload_with=connection)
    for column in table.c:
        if column.name == "id" or column.name.endswith("_id"):
            column.type = sa.Uuid()
    return table


def upgrade():
    connection = op.get_bind()
    metadata = sa.MetaData()
    lines = _table("payment_sheet_line", metadata, connection)
    sheets = _table("payment_sheet", metadata, connection)
    details = _table("shabbat_detail", metadata, connection)
    open_ids = (
        connection.execute(
            sa.select(sheets.c.id).where(sheets.c.status.in_(["open", "pending_approval"]))
        )
        .scalars()
        .all()
    )
    if not open_ids:
        return
    connection.execute(
        lines.delete().where(
            lines.c.payment_sheet_id.in_(open_ids),
            lines.c.demand_kind == "minimum",
            lines.c.payment_status == "unpaid",
        )
    )
    parents = (
        connection.execute(
            sa.select(lines).where(
                lines.c.payment_sheet_id.in_(open_ids),
                lines.c.component_key == "shabbat",
                lines.c.parent_line_id.is_(None),
            )
        )
        .mappings()
        .all()
    )
    now = datetime.now(UTC)
    for parent in parents:
        selected = connection.execute(
            sa.select(sa.func.count())
            .select_from(details)
            .where(
                details.c.payment_sheet_line_id == parent["id"],
                details.c.is_selected.is_(True),
            )
        ).scalar_one()
        child_amounts = (
            connection.execute(
                sa.select(lines.c.calculated_amount).where(lines.c.parent_line_id == parent["id"])
            )
            .scalars()
            .all()
        )
        total = _round(sum((Decimal(amount) for amount in child_amounts), Decimal("0")))
        connection.execute(
            lines.update()
            .where(lines.c.id == parent["id"])
            .values(units=Decimal(selected), calculated_amount=total, updated_at=now)
        )


def downgrade():
    # The removed unpaid charges were derived and are not reconstructed.
    pass
