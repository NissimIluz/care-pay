"""Shared Flask extensions, initialized in create_app().

Keeping them here (rather than in __init__.py) avoids circular imports: models import
``db`` from this module without importing the application factory.
"""
from __future__ import annotations

from flask_cors import CORS
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()
cors = CORS()
