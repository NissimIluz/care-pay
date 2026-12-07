"""Persistent request and exception logging. See docs/01-architecture.md."""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from time import perf_counter
from traceback import extract_tb
from uuid import uuid4

from flask import Flask, g, has_request_context, request


def _exception_details(exc: BaseException, seen: set[int] | None = None) -> dict:
    """Keep stack locations and types, excluding messages, source lines and local values.

    Database/SDK exception messages can contain SQL parameters, credentials or prompts.
    """
    seen = seen if seen is not None else set()
    seen.add(id(exc))
    details = {
        "type": type(exc).__name__,
        "frames": [
            {"file": frame.filename, "line": frame.lineno, "function": frame.name}
            for frame in extract_tb(exc.__traceback__)
        ],
    }
    cause = exc.__cause__
    if cause is None and not exc.__suppress_context__:
        cause = exc.__context__
    if cause is not None and id(cause) not in seen:
        details["cause"] = _exception_details(cause, seen)
    return details


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        if has_request_context():
            entry.update(
                request_id=g.get("request_id"),
                method=request.method,
                # Templates identify the endpoint without logging employee IDs or URL inputs.
                route=request.url_rule.rule if request.url_rule else "<unmatched>",
            )
        for field in ("status", "duration_ms"):
            if hasattr(record, field):
                entry[field] = getattr(record, field)
        if record.exc_info and record.exc_info[1] is not None:
            entry["exception"] = _exception_details(record.exc_info[1])
        return json.dumps(entry, ensure_ascii=True)


def configure_logging(app: Flask) -> None:
    # Each factory-created app owns its handlers; tests and other app instances stay isolated.
    logger = logging.Logger(app.name, level=logging.INFO)  # noqa: LOG001 - app-owned, not global
    logger.propagate = False
    formatter = JsonFormatter()
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    app.logger = logger

    try:
        max_bytes = int(app.config["LOG_MAX_BYTES"])
        backup_count = int(app.config["LOG_BACKUP_COUNT"])
        if max_bytes <= 0 or backup_count <= 0:
            raise ValueError("Log size and backup count must be positive")
        log_file = Path(app.config["LOG_FILE"])
        if not log_file.is_absolute():
            log_file = Path(app.root_path).parent / log_file
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_file, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    except Exception:
        logger.exception("logging_setup_failed")
        raise

    @app.before_request
    def log_request_start():
        g.request_id = uuid4().hex
        g.request_started_at = perf_counter()
        app.logger.info("request_started")

    @app.after_request
    def log_request_completion(response):
        response.headers["X-Request-ID"] = g.request_id
        level = logging.INFO
        if response.status_code >= 500:
            level = logging.ERROR
        elif response.status_code >= 400:
            level = logging.WARNING
        app.logger.log(
            level,
            "request_completed",
            extra={
                "status": response.status_code,
                "duration_ms": round((perf_counter() - g.request_started_at) * 1000, 3),
            },
        )
        return response

    @app.teardown_request
    def log_request_teardown_error(exc):
        # Covers errors that escape response handling, including debug propagation.
        if exc is not None and not g.get("exception_logged", False):
            log_request_exception(app, exc)


def log_request_exception(app: Flask, exc: BaseException) -> None:
    g.exception_logged = True
    app.logger.error("request_failed", exc_info=(type(exc), exc, exc.__traceback__))
