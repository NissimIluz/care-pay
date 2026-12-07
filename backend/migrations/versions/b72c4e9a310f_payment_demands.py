"""Independent weekly and Shabbat payment demands (D20).

Revision ID: b72c4e9a310f
Revises: 6545921e1b01
"""

import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

import sqlalchemy as sa
from alembic import op

revision = "b72c4e9a310f"
down_revision = "6545921e1b01"
branch_labels = None
depends_on = None


def _round(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _table(name, metadata, connection):
    table = sa.Table(name, metadata, autoload_with=connection)
    # SQLite reflects UUID storage as CHAR(32); keep the same UUID processors as PostgreSQL.
    for column in table.c:
        if column.name == "id" or column.name.endswith("_id"):
            column.type = sa.Uuid()
    return table


def upgrade():
    with op.batch_alter_table("payment_sheet_line") as batch:
        batch.add_column(
            sa.Column("is_summary", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch.add_column(sa.Column("parent_line_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("demand_date", sa.Date(), nullable=True))
        batch.add_column(sa.Column("demand_kind", sa.String(), nullable=True))
        batch.add_column(sa.Column("unit_rate", sa.Numeric(12, 2), nullable=True))
        batch.create_foreign_key("fk_line_parent", "payment_sheet_line", ["parent_line_id"], ["id"])
        batch.create_index("ix_payment_sheet_line_parent_line_id", ["parent_line_id"])
    _backfill(op.get_bind())


def _backfill(connection):
    """Use stored amounts/dates, never today's employment terms; closed sheets stay intact."""
    metadata = sa.MetaData()
    lines = _table("payment_sheet_line", metadata, connection)
    sheets = _table("payment_sheet", metadata, connection)
    weekly = _table("weekly_demand", metadata, connection)
    shabbat = _table("shabbat_detail", metadata, connection)
    parents = (
        connection.execute(
            sa.select(lines)
            .join(sheets, lines.c.payment_sheet_id == sheets.c.id)
            .where(
                sheets.c.status != "closed",
                lines.c.component_key.in_(["pocket_money", "food", "shabbat"]),
            )
        )
        .mappings()
        .all()
    )
    now = datetime.now(UTC)
    for parent in parents:
        total = parent["calculated_amount"]
        demands = []
        if parent["component_key"] == "shabbat":
            details = (
                connection.execute(
                    sa.select(shabbat)
                    .where(shabbat.c.payment_sheet_line_id == parent["id"])
                    .order_by(shabbat.c.shabbat_date)
                )
                .mappings()
                .all()
            )
            rate = (
                details[0]["rate"]
                if details
                else (_round(total / parent["units"]) if parent["units"] else Decimal(0))
            )
            demands = [
                ("shabbat", d["shabbat_date"], Decimal(1), d["rate"])
                for d in details
                if d["is_selected"]
            ]
            remaining = _round(total - sum((d[3] for d in demands), Decimal(0)))
            if remaining < 0:
                raise RuntimeError("Stored Shabbat amounts disagree with their selections.")
            if remaining > 0:
                demands.append(
                    (
                        "minimum",
                        None,
                        max(Decimal(0), (parent["units"] or 0) - len(demands)),
                        remaining,
                    )
                )
        else:
            dates = (
                connection.execute(
                    sa.select(weekly.c.demand_date)
                    .where(weekly.c.payment_sheet_id == parent["payment_sheet_id"])
                    .order_by(weekly.c.demand_date)
                )
                .scalars()
                .all()
            )
            if not dates and total != 0:
                raise RuntimeError("A weekly amount has no stored demand dates.")
            rate = _round(total / len(dates)) if dates else Decimal(0)
            # Final row absorbs any historic rounding remainder; the total never changes.
            demands = [
                (
                    "weekly",
                    day,
                    Decimal(1),
                    rate if i < len(dates) - 1 else total - rate * (len(dates) - 1),
                )
                for i, day in enumerate(dates)
            ]
        connection.execute(
            lines.update().where(lines.c.id == parent["id"]).values(is_summary=True, unit_rate=rate)
        )
        for kind, day, units, amount in demands:
            values = dict(parent)
            values.update(
                id=uuid.uuid4(),
                parent_line_id=parent["id"],
                is_summary=False,
                demand_kind=kind,
                demand_date=day,
                unit_rate=rate,
                units=units,
                minimum_units=None,
                calculated_amount=amount,
                employee_deduction=Decimal("0.00"),
                created_at=now,
                updated_at=now,
            )
            # Paid aggregate payments were full payments: retain status and evidence on all
            # children so the upgrade never reopens or invents an unpaid obligation.
            connection.execute(lines.insert().values(**values))


def downgrade():
    connection = op.get_bind()
    lines = _table("payment_sheet_line", sa.MetaData(), connection)
    parents = connection.execute(sa.select(lines).where(lines.c.is_summary)).mappings().all()
    fields = [
        "payment_method",
        "payment_status",
        "reference",
        "cash_payment_date",
        "cash_reference",
    ]
    for parent in parents:
        children = (
            connection.execute(sa.select(lines).where(lines.c.parent_line_id == parent["id"]))
            .mappings()
            .all()
        )
        if children:
            if any(any(child[f] != children[0][f] for f in fields) for child in children):
                raise RuntimeError("Cannot downgrade independently recorded payments without loss.")
            values = {f: children[0][f] for f in fields}
            dates = [child["paid_at"] for child in children if child["paid_at"]]
            values["paid_at"] = max(dates) if dates else None
            connection.execute(lines.update().where(lines.c.id == parent["id"]).values(**values))
    connection.execute(lines.delete().where(lines.c.parent_line_id.is_not(None)))
    with op.batch_alter_table("payment_sheet_line") as batch:
        batch.drop_index("ix_payment_sheet_line_parent_line_id")
        batch.drop_constraint("fk_line_parent", type_="foreignkey")
        for column in ["unit_rate", "demand_kind", "demand_date", "parent_line_id", "is_summary"]:
            batch.drop_column(column)
