"""The shipped migrations build the schema on a SQLite file, which is the local database."""

import sqlalchemy as sa

from app import create_app
from app.config import Config
from app.extensions import db


def test_alembic_upgrade_head_on_sqlite(tmp_path):
    from flask_migrate import upgrade

    db_file = tmp_path / "carepay.db"

    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + db_file.as_posix()
        LOG_FILE = str(tmp_path / "requests.log")

    app = create_app(TestConfig)
    try:
        with app.app_context():
            upgrade()
            names = set(
                db.session.execute(
                    sa.text("SELECT name FROM sqlite_master WHERE type = 'table'")
                ).scalars()
            )
    finally:
        for handler in app.logger.handlers:
            handler.close()

    assert db_file.is_file()
    assert {"employee", "bank_account", "employment_term", "payment_sheet", "payment_sheet_line"} <= names
