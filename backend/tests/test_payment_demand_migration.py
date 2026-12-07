"""Exercise the real schema upgrade/backfill on SQLite, without touching the configured DB."""

import importlib
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


@pytest.fixture
def legacy_database():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            importlib.import_module("migrations.versions.6545921e1b01_initial_schema").upgrade()
        metadata = sa.MetaData()
        metadata.reflect(connection)
        for table in metadata.tables.values():
            for column in table.c:
                if column.name == "id" or column.name.endswith("_id"):
                    column.type = sa.Uuid()
        now = datetime.now(UTC)

        def insert(table, **values):
            values.setdefault("id", uuid.uuid4())
            values.update(created_at=now, updated_at=now)
            connection.execute(metadata.tables[table].insert().values(**values))
            return values["id"]

        employee = insert(
            "employee",
            first_name="Migration",
            last_name="Test",
            work_start_date=date(2026, 11, 23),
            is_active=True,
        )
        parents = {}
        # Different months are used only to satisfy the unique sheet constraint; the stored
        # demand dates/amounts deliberately drive the migration rather than employment terms.
        for month, status in [(11, "open"), (10, "pending_approval"), (9, "closed")]:
            sheet = insert(
                "payment_sheet",
                employee_id=employee,
                period_year=2026,
                period_month=month,
                status=status,
                obligated_days=Decimal(8),
            )
            for day in [23, 30]:
                insert("weekly_demand", payment_sheet_id=sheet, demand_date=date(2026, 11, day))
            for key, units, amount in [
                ("food", "2", "400.00"),
                ("pocket_money", "2", "200.01"),
                ("shabbat", "1.07", "470.80"),
            ]:
                parent = insert(
                    "payment_sheet_line",
                    payment_sheet_id=sheet,
                    component_key=key,
                    name=key,
                    payee="employee",
                    units=Decimal(units),
                    minimum_units=Decimal("1.07") if key == "shabbat" else None,
                    calculated_amount=Decimal(amount),
                    employee_deduction=Decimal(0),
                    payment_method="bank_transfer",
                    payment_status="paid" if key == "food" else "unpaid",
                    reference="HISTORIC-FOOD" if key == "food" else None,
                    paid_at=now if key == "food" else None,
                )
                parents[(status, key)] = parent
                if key == "shabbat":
                    insert(
                        "shabbat_detail",
                        payment_sheet_line_id=parent,
                        shabbat_date=date(2026, 11, 28),
                        is_selected=True,
                        rate=Decimal(440),
                    )
        yield connection, context, parents
    engine.dispose()


def _upgrade(connection, context):
    migration = importlib.import_module("migrations.versions.b72c4e9a310f_payment_demands")
    with Operations.context(context):
        migration.upgrade()
    return migration._table("payment_sheet_line", sa.MetaData(), connection)


def test_upgrade_preserves_historic_totals_evidence_and_closed_sheets(legacy_database):
    connection, context, parents = legacy_database
    lines = _upgrade(connection, context)
    for (status, key), parent_id in parents.items():
        parent = (
            connection.execute(sa.select(lines).where(lines.c.id == parent_id)).mappings().one()
        )
        children = (
            connection.execute(
                sa.select(lines)
                .where(lines.c.parent_line_id == parent_id)
                .order_by(lines.c.demand_date.asc().nullslast())
            )
            .mappings()
            .all()
        )
        if status == "closed":
            assert parent["is_summary"] is False
            assert children == []
            continue
        assert parent["is_summary"] is True
        assert len(children) == 2
        assert sum(child["calculated_amount"] for child in children) == parent["calculated_amount"]
        if key == "shabbat":
            assert [(c["demand_kind"], c["calculated_amount"]) for c in children] == [
                ("shabbat", Decimal("440.00")),
                ("minimum", Decimal("30.80")),
            ]
        if key == "food":
            assert all(
                c["payment_status"] == "paid"
                and c["reference"] == "HISTORIC-FOOD"
                and c["paid_at"] == parent["paid_at"]
                for c in children
            )
        if key == "pocket_money":
            assert [c["calculated_amount"] for c in children] == [
                Decimal("100.01"),
                Decimal("100.00"),
            ]


def test_open_sheets_drop_unpaid_shabbat_minimum_charges(legacy_database):
    connection, context, parents = legacy_database
    _upgrade(connection, context)
    migration = importlib.import_module("migrations.versions.a91c4e2b7d10_shabbat_minimum_note")
    with Operations.context(context):
        migration.upgrade()
    lines = migration._table("payment_sheet_line", sa.MetaData(), connection)
    for status in ("open", "pending_approval"):
        parent = (
            connection.execute(sa.select(lines).where(lines.c.id == parents[(status, "shabbat")]))
            .mappings()
            .one()
        )
        children = (
            connection.execute(sa.select(lines).where(lines.c.parent_line_id == parent["id"]))
            .mappings()
            .all()
        )
        assert parent["calculated_amount"] == Decimal("440.00")
        assert parent["units"] == Decimal("1")
        assert [(c["demand_kind"], c["calculated_amount"]) for c in children] == [
            ("shabbat", Decimal("440.00"))
        ]
    closed = (
        connection.execute(sa.select(lines).where(lines.c.id == parents[("closed", "shabbat")]))
        .mappings()
        .one()
    )
    assert closed["calculated_amount"] == Decimal("470.80")
    assert (
        connection.scalar(
            sa.select(sa.func.count())
            .select_from(lines)
            .where(lines.c.parent_line_id == closed["id"])
        )
        == 0
    )


def test_downgrade_recombines_unchanged_payment_records(legacy_database):
    connection, context, parents = legacy_database
    _upgrade(connection, context)
    migration = importlib.import_module("migrations.versions.b72c4e9a310f_payment_demands")
    with Operations.context(context):
        migration.downgrade()
    lines = migration._table("payment_sheet_line", sa.MetaData(), connection)
    assert "parent_line_id" not in lines.c
    assert connection.scalar(sa.select(sa.func.count()).select_from(lines)) == len(parents)
    food = (
        connection.execute(sa.select(lines).where(lines.c.id == parents[("open", "food")]))
        .mappings()
        .one()
    )
    assert food["payment_status"] == "paid"
    assert food["reference"] == "HISTORIC-FOOD"


def test_downgrade_refuses_to_discard_distinct_payments(legacy_database):
    connection, context, parents = legacy_database
    lines = _upgrade(connection, context)
    child = connection.scalar(
        sa.select(lines.c.id).where(lines.c.parent_line_id == parents[("open", "food")]).limit(1)
    )
    connection.execute(lines.update().where(lines.c.id == child).values(reference="DIFFERENT"))
    migration = importlib.import_module("migrations.versions.b72c4e9a310f_payment_demands")
    with Operations.context(context), pytest.raises(RuntimeError, match="without loss"):
        migration.downgrade()
