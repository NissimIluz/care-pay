"""Allow more than one bank account per employee.

Revision ID: e8b1c4d27a90
Revises: b72c4e9a310f
"""

import sqlalchemy as sa
from alembic import op

revision = "e8b1c4d27a90"
down_revision = "b72c4e9a310f"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        _drop_employee_unique_sqlite()
    else:
        inspector = sa.inspect(bind)
        for constraint in inspector.get_unique_constraints("bank_account"):
            if constraint.get("column_names") == ["employee_id"] and constraint.get("name"):
                op.drop_constraint(constraint["name"], "bank_account", type_="unique")
        inspector = sa.inspect(bind)
        for index in inspector.get_indexes("bank_account"):
            columns = index.get("column_names")
            if index.get("unique") and columns == ["employee_id"] and index.get("name"):
                op.drop_index(index["name"], table_name="bank_account")
    inspector = sa.inspect(bind)
    names = {index["name"] for index in inspector.get_indexes("bank_account")}
    if "ix_bank_account_employee_id" not in names:
        op.create_index("ix_bank_account_employee_id", "bank_account", ["employee_id"])


def _drop_employee_unique_sqlite() -> None:
    """Drop the old one-account rule when an earlier SQLite file still has it.

    A fresh install does not create that rule. SQLite may store it as a named unique
    constraint or as ``sqlite_autoindex_*``, which DROP INDEX will not remove.
    """
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    constraint_names = [
        constraint["name"]
        for constraint in inspector.get_unique_constraints("bank_account")
        if constraint.get("column_names") == ["employee_id"] and constraint.get("name")
    ]
    index_names = [
        index["name"]
        for index in inspector.get_indexes("bank_account")
        if index.get("unique")
        and index.get("column_names") == ["employee_id"]
        and index.get("name")
        and not str(index["name"]).startswith("sqlite_autoindex_")
    ]
    autoindexes = [
        index["name"]
        for index in inspector.get_indexes("bank_account")
        if index.get("unique")
        and index.get("column_names") == ["employee_id"]
        and index.get("name")
        and str(index["name"]).startswith("sqlite_autoindex_")
    ]
    if not constraint_names and not index_names and not autoindexes:
        return
    with op.batch_alter_table("bank_account") as batch:
        for name in constraint_names:
            batch.drop_constraint(name, type_="unique")
        for name in index_names:
            batch.drop_index(name)
        for name in autoindexes:
            batch.drop_constraint(name, type_="unique")


def downgrade():
    op.drop_index("ix_bank_account_employee_id", table_name="bank_account")
    op.create_unique_constraint("bank_account_employee_id_key", "bank_account", ["employee_id"])
