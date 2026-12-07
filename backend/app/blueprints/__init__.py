"""Blueprint registration. Blueprints are thin; logic lives in app/services/."""
from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    from .ai import bp as ai_bp
    from .employees import bp as employees_bp
    from .employment_terms import bp as terms_bp
    from .meta import bp as meta_bp
    from .payment_sheets import bp as sheets_bp

    app.register_blueprint(employees_bp)
    app.register_blueprint(terms_bp)
    app.register_blueprint(sheets_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(meta_bp)
