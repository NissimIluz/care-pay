"""The downloadable app serves the built UI and keeps its own SQLite file."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from app import create_app
from app.config import Config

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "carepay_desktop", REPO / "packaging" / "carepay_desktop.py"
)
assert spec is not None and spec.loader is not None
desktop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(desktop)


def test_desktop_database_stays_in_the_chosen_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREPAY_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.invalid/carepay")
    monkeypatch.setenv("CAREPAY_WEB_DIST", "")
    monkeypatch.setenv("CAREPAY_SERVE_UI", "")
    monkeypatch.setenv("CAREPAY_MIGRATIONS", "")
    monkeypatch.setenv("LOG_FILE", "logs/carepay.log")
    desktop.configure_process()
    assert f"sqlite:///{(tmp_path / 'carepay.db').resolve().as_posix()}" == desktop.os.environ[
        "DATABASE_URL"
    ]
    assert desktop.os.environ["LOG_FILE"].endswith("carepay.log")


def test_packaged_ui_is_served_beside_the_api(tmp_path, monkeypatch):
    dist = tmp_path / "ui"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>CarePay</title>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)\n", encoding="utf-8")
    monkeypatch.setenv("CAREPAY_WEB_DIST", str(dist))
    monkeypatch.setenv("CAREPAY_SERVE_UI", "1")

    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + (tmp_path / "app.db").as_posix()
        LOG_FILE = str(tmp_path / "requests.log")

    app = create_app(TestConfig)
    client = app.test_client()
    try:
        home = client.get("/")
        deep = client.get("/employees/some-worker")
        script = client.get("/assets/app.js")
        health = client.get("/api/health")
        missing = client.get("/assets/missing.js")
    finally:
        for handler in app.logger.handlers:
            handler.close()

    assert home.status_code == 200
    assert b"CarePay" in home.data
    assert deep.status_code == 200
    assert b"CarePay" in deep.data
    assert script.status_code == 200
    assert script.data.startswith(b"console.log")
    assert health.status_code == 200
    assert health.is_json
    assert missing.status_code == 404
