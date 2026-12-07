"""CarePay Flask application factory.

See docs/01-architecture.md for the overall structure. Blueprints are thin; business logic
lives in app/services/.
"""
from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, abort, send_from_directory

from .blueprints import register_blueprints
from .config import Config
from .errors import register_error_handlers
from .extensions import cors, db, migrate
from .logging_config import configure_logging


def create_app(config_object: type = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    configure_logging(app)
    _configure_sqlite(app)

    try:
        db.init_app(app)
        migrate.init_app(app, db)
        cors.init_app(app, resources={r"/api/*": {"origins": config_object.CORS_ORIGINS}})

        # Import models so SQLAlchemy/Alembic see them in the metadata.
        from . import models  # noqa: F401

        register_error_handlers(app)
        register_blueprints(app)
        _register_desktop_ui(app)
    except Exception:
        app.logger.exception("application_startup_failed")
        raise

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    app.logger.info("application_started")
    return app


def _register_desktop_ui(app: Flask) -> None:
    """Serve the built operator UI from the same origin as the API.

    Used by the downloadable Windows and Mac app. Development keeps using the Vite server.
    """
    if os.environ.get("CAREPAY_SERVE_UI") != "1":
        return
    raw = os.environ.get("CAREPAY_WEB_DIST", "").strip()
    if not raw:
        return
    dist = Path(raw)
    if not (dist / "index.html").is_file():
        app.logger.warning("desktop_ui_missing")
        return

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def desktop_ui(path: str):
        if path == "api" or path.startswith("api/"):
            abort(404)
        relative = Path(path)
        if any(part == ".." for part in relative.parts):
            abort(404)
        if path and (dist / relative).is_file():
            return send_from_directory(dist, path)
        if path and "." in relative.name:
            abort(404)
        return send_from_directory(dist, "index.html")


def _configure_sqlite(app: Flask) -> None:
    """Let Flask's dev server use one SQLite file from more than one thread."""
    uri = str(app.config.get("SQLALCHEMY_DATABASE_URI", ""))
    if not uri.startswith("sqlite"):
        return
    options = dict(app.config.get("SQLALCHEMY_ENGINE_OPTIONS") or {})
    connect_args = dict(options.get("connect_args") or {})
    connect_args.setdefault("check_same_thread", False)
    options["connect_args"] = connect_args
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = options
