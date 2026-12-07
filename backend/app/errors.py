"""Consistent JSON error handling.

Error body shape (see docs/07-api.md):
    { "error": { "code": "...", "message": "...", "details": {...} } }
"""
from __future__ import annotations

from typing import Any

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from .logging_config import log_request_exception


class ApiError(Exception):
    """Raise from services/blueprints to return a structured error response."""

    def __init__(
        self,
        code: str,
        message: str,
        status: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


def _body(code: str, message: str, details: dict[str, Any] | None = None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}})


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def _handle_api_error(exc: ApiError):
        return _body(exc.code, exc.message, exc.details), exc.status

    @app.errorhandler(HTTPException)
    def _handle_http_error(exc: HTTPException):
        return _body(exc.name.lower().replace(" ", "_"), exc.description or exc.name), exc.code

    @app.errorhandler(Exception)
    def _handle_unexpected(exc: Exception):
        log_request_exception(app, exc)
        return _body("internal_error", "An unexpected error occurred"), 500
