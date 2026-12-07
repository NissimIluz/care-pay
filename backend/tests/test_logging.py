"""Request/error logging tests use a temporary file and never contact a database or LLM."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from flask import current_app

from app import create_app
from app.config import Config
from app.errors import ApiError
from app.extensions import db


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def logged_app(tmp_path):
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        LOG_FILE = str(tmp_path / "logs" / "carepay.log")

    app = create_app(TestConfig)
    yield app, Path(TestConfig.LOG_FILE)
    for handler in app.logger.handlers[:]:
        handler.close()
        app.logger.removeHandler(handler)


@pytest.mark.parametrize(
    "method,path,status",
    [
        ("GET", "/api/health", 200),
        ("HEAD", "/api/health", 200),
        ("OPTIONS", "/api/health", 200),
        ("POST", "/api/health", 405),
        ("GET", "/missing", 404),
    ],
)
def test_requests_have_start_completion_and_matching_id(logged_app, method, path, status):
    app, log_path = logged_app
    response = app.test_client().open(path, method=method)
    records = _read(log_path)
    started = [r for r in records if r["event"] == "request_started"]
    completed = [r for r in records if r["event"] == "request_completed"]
    assert len(started) == len(completed) == 1
    assert started[0]["request_id"] == completed[0]["request_id"]
    assert completed[0]["request_id"] == response.headers["X-Request-ID"]
    assert completed[0]["method"] == method
    assert completed[0]["status"] == response.status_code == status
    assert completed[0]["duration_ms"] >= 0
    assert completed[0]["level"] == ("WARNING" if status >= 400 else "INFO")
    assert completed[0]["timestamp"].endswith("+00:00")


def test_validation_and_sensitive_inputs_are_not_logged(logged_app):
    app, log_path = logged_app

    @app.post("/validation/<name>")
    def validation(name):
        raise ApiError("validation_error", f"Invalid name: {name}", details={"bank": "998877"})

    client = app.test_client()
    response = client.post(
        "/validation/private-worker?token=secret-query",
        json={"account_number": "998877", "password": "secret-body"},
        headers={"Authorization": "Bearer secret-header", "Cookie": "session=secret-cookie"},
    )
    assert response.status_code == 400
    assert response.json["error"]["code"] == "validation_error"
    client.get("/missing/private-path?token=secret-query")
    text = log_path.read_text(encoding="utf-8")
    for secret in (
        "private-worker", "secret-query", "998877", "secret-body", "secret-header",
        "secret-cookie", "private-path",
    ):
        assert secret not in text
    assert '"route": "/validation/<name>"' in text
    assert '"route": "<unmatched>"' in text


def test_unexpected_exception_logs_stack_and_returns_json_500(logged_app):
    app, log_path = logged_app

    @app.get("/crash")
    def crash():
        try:
            raise ValueError("secret-database-password")
        except ValueError as exc:
            raise RuntimeError("secret-bank-account") from exc

    response = app.test_client().get("/crash")
    assert response.status_code == 500
    assert response.json["error"]["code"] == "internal_error"
    records = _read(log_path)
    failures = [r for r in records if r["event"] == "request_failed"]
    assert len(failures) == 1
    failure = failures[0]
    assert failure["level"] == "ERROR"
    assert failure["request_id"] == response.headers["X-Request-ID"]
    assert failure["exception"]["type"] == "RuntimeError"
    assert failure["exception"]["cause"]["type"] == "ValueError"
    assert any(f["function"] == "crash" for f in failure["exception"]["frames"])
    assert records[-1]["event"] == "request_completed"
    assert records[-1]["level"] == "ERROR"
    assert records[-1]["status"] == 500
    assert "secret-" not in log_path.read_text(encoding="utf-8")


def test_caught_exception_is_persisted_even_when_response_is_successful(logged_app):
    app, log_path = logged_app

    @app.get("/recovered")
    def recovered():
        try:
            raise ConnectionError("secret-provider-key")
        except ConnectionError:
            current_app.logger.exception("AI provider error")
        return {"reply": "Unavailable"}

    response = app.test_client().get("/recovered")
    records = _read(log_path)
    failure = next(r for r in records if r["event"] == "AI provider error")
    assert failure["exception"]["type"] == "ConnectionError"
    assert failure["request_id"] == response.headers["X-Request-ID"]
    assert response.status_code == 200
    assert "secret-provider-key" not in log_path.read_text(encoding="utf-8")


def test_exception_escaping_response_handling_is_logged_at_teardown(logged_app):
    app, log_path = logged_app

    @app.get("/interrupted")
    def interrupted():
        raise SystemExit("secret-exit-message")

    with pytest.raises(SystemExit):
        app.test_client().get("/interrupted")
    records = _read(log_path)
    assert records[-2]["event"] == "request_started"
    assert records[-1]["event"] == "request_failed"
    assert records[-1]["request_id"] == records[-2]["request_id"]
    assert records[-1]["exception"]["type"] == "SystemExit"
    assert "secret-exit-message" not in log_path.read_text(encoding="utf-8")


def test_requests_have_unique_ids_and_ignore_client_supplied_id(logged_app):
    app, log_path = logged_app
    client = app.test_client()
    ids = [
        client.get("/api/health", headers={"X-Request-ID": "client-input"}).headers["X-Request-ID"]
        for _ in range(2)
    ]
    assert ids[0] != ids[1]
    assert "client-input" not in log_path.read_text(encoding="utf-8")


def test_files_rotate_and_keep_a_bounded_number_of_backups(logged_app):
    app, log_path = logged_app
    file_handler = next(h for h in app.logger.handlers if hasattr(h, "maxBytes"))
    file_handler.maxBytes = 600
    file_handler.backupCount = 2
    for _ in range(20):
        app.test_client().get("/api/health")
    assert sorted(p.name for p in log_path.parent.iterdir()) == [
        "carepay.log", "carepay.log.1", "carepay.log.2"
    ]
    assert _read(log_path)[-1]["event"] == "request_completed"
    assert _read(log_path)[-1]["status"] == 200


def test_separate_app_instances_do_not_duplicate_or_redirect_logs(logged_app, tmp_path):
    first, first_path = logged_app

    class OtherConfig(Config):
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        LOG_FILE = str(tmp_path / "other.log")

    second = create_app(OtherConfig)
    try:
        first.test_client().get("/api/health")
        second.test_client().get("/missing")
        assert [r["status"] for r in _read(first_path) if "status" in r] == [200]
        assert [r["status"] for r in _read(Path(OtherConfig.LOG_FILE)) if "status" in r] == [404]
    finally:
        for handler in second.logger.handlers:
            handler.close()


def test_startup_failure_is_logged_and_still_raised(monkeypatch, tmp_path):
    class BrokenConfig(Config):
        LOG_FILE = str(tmp_path / "startup.log")

    def fail_init(app):
        # Retain the logger so the test can close the file handle even though creation fails.
        loggers.append(app.logger)
        raise RuntimeError("secret-connection-string")

    loggers = []
    monkeypatch.setattr(db, "init_app", fail_init)
    try:
        with pytest.raises(RuntimeError):
            create_app(BrokenConfig)
        record = _read(Path(BrokenConfig.LOG_FILE))[-1]
        assert record["event"] == "application_startup_failed"
        assert record["exception"]["type"] == "RuntimeError"
        assert "secret-connection-string" not in Path(BrokenConfig.LOG_FILE).read_text()
    finally:
        for logger in loggers:
            for handler in logger.handlers:
                handler.close()
