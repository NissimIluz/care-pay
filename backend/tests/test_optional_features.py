"""Optional .env features stay off, with a notice, instead of blocking payroll."""
from __future__ import annotations

import os

import pytest

from app import create_app
from app.config import Config
from app.services.optional_features import ASSISTANT_NOTICE, optional_notices


class _LocalConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    OPENAI_API_KEY = ""
    AI_PROVIDER = "openai"


class _AssistantConfig(_LocalConfig):
    OPENAI_API_KEY = "test-key"
    LOG_FILE = os.devnull


@pytest.fixture
def client(tmp_path):
    class ConfigForTest(_LocalConfig):
        LOG_FILE = str(tmp_path / "carepay.log")

    app = create_app(ConfigForTest)
    yield app.test_client()
    for handler in app.logger.handlers[:]:
        handler.close()
        app.logger.removeHandler(handler)


def test_blank_openai_key_reports_the_assistant_and_a_key_clears_it():
    assert optional_notices({"AI_PROVIDER": "openai", "OPENAI_API_KEY": ""}) == [
        {"feature": "assistant", "message": ASSISTANT_NOTICE}
    ]
    assert optional_notices({"AI_PROVIDER": "openai", "OPENAI_API_KEY": "test-key"}) == []


def test_setup_endpoint_lists_the_assistant_until_the_key_is_set(client):
    response = client.get("/api/meta/setup")
    assert response.status_code == 200
    assert response.get_json() == {
        "notices": [{"feature": "assistant", "message": ASSISTANT_NOTICE}]
    }


def test_chat_returns_the_notice_without_calling_the_provider(client, monkeypatch):
    monkeypatch.setattr("app.blueprints.ai.get_sheet_or_404", lambda *_args, **_kwargs: object())

    def fail_provider(*_args, **_kwargs):
        raise AssertionError("provider should not be called")

    monkeypatch.setattr("app.blueprints.ai.get_provider", fail_provider)
    response = client.post(
        "/api/employees/00000000-0000-4000-8000-000000000001"
        "/sheets/00000000-0000-4000-8000-000000000002/ai/chat",
        json={"message": "why is this amount what it is?"},
    )
    assert response.status_code == 200
    assert response.get_json() == {"reply": ASSISTANT_NOTICE}


def test_configured_assistant_has_no_setup_notice():
    app = create_app(_AssistantConfig)
    try:
        response = app.test_client().get("/api/meta/setup")
        assert response.get_json() == {"notices": []}
    finally:
        for handler in app.logger.handlers[:]:
            handler.close()
            app.logger.removeHandler(handler)
