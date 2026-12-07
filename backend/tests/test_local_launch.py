"""The download launcher creates a local .env and does not replace one the operator added."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("carepay_start", ROOT / "start.py")
assert spec is not None and spec.loader is not None
start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(start)


def test_missing_env_becomes_a_local_database_and_an_existing_file_is_kept(tmp_path):
    example = tmp_path / ".env.example"
    example.write_text(
        "DATABASE_URL=postgresql+psycopg://user:secret@db.example.com:5432/carepay\n"
        "OPENAI_API_KEY=\n",
        encoding="utf-8",
    )

    assert start.ensure_env(tmp_path) == "created"
    created = (tmp_path / ".env").read_text(encoding="utf-8")
    assert f"DATABASE_URL={start.LOCAL_DATABASE_URL}" in created
    assert "db.example.com" not in created
    assert "secret" not in created
    assert start.is_bundled_local_database(start.read_env(tmp_path / ".env")["DATABASE_URL"])

    (tmp_path / ".env").write_text(
        "DATABASE_URL=postgresql+psycopg://user:secret@remote.example:5432/payroll\n"
        "OPENAI_API_KEY=sk-local-operator\n",
        encoding="utf-8",
    )
    assert start.ensure_env(tmp_path) == "existing"
    kept = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "remote.example" in kept
    assert "sk-local-operator" in kept
    assert not start.is_bundled_local_database(start.read_env(tmp_path / ".env")["DATABASE_URL"])


def test_launcher_uses_the_same_assistant_notice_as_the_api():
    from app.services.optional_features import ASSISTANT_NOTICE

    assert start.ASSISTANT_NOTICE == ASSISTANT_NOTICE
