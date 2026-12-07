"""Application configuration, loaded from the environment (repo-root .env in dev).

The employment-term defaults seed each new employee's dynamic ``employment_term`` rows.
See docs/03-employment-terms.md and the repo-root .env.example for the canonical values.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

# backend/app/config.py -> repository root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_URL = "sqlite:///data/carepay.db"

# Load the repo-root .env in development. In production, real env vars take precedence.
load_dotenv(find_dotenv())


def _dec(name: str, default: str) -> Decimal:
    return Decimal(os.getenv(name, default))


def _int(name: str, default: str) -> int:
    return int(os.getenv(name, default))


def resolve_database_url(raw: str | None) -> str:
    """Point a relative SQLite URL at the repository, independent of the working directory.

    ``sqlite:///data/carepay.db`` becomes an absolute file URL under the repo root.
    ``sqlite:///:memory:``, an already-absolute SQLite URL, and any other engine are unchanged.
    The parent directory of a relative SQLite file is created so the first migration can open it.
    """
    value = (raw or "").strip() or DEFAULT_DATABASE_URL
    prefix = "sqlite:///"
    if not value.startswith(prefix) or value.startswith("sqlite:////"):
        return value
    relative = value.removeprefix(prefix)
    if relative == ":memory:" or (len(relative) >= 2 and relative[1] == ":"):
        return value
    path = (_REPO_ROOT / relative).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return prefix + path.as_posix()


@dataclass(frozen=True)
class EmploymentDefaults:
    """Seed values for a new employee's components. See docs/03-employment-terms.md."""

    base_salary: Decimal = field(default_factory=lambda: _dec("DEFAULT_BASE_SALARY", "6500"))
    shabbat_rate: Decimal = field(default_factory=lambda: _dec("DEFAULT_SHABBAT_RATE", "440"))
    min_shabbatot: int = field(default_factory=lambda: _int("DEFAULT_MIN_SHABBATOT", "3"))
    pocket_money_weekly: Decimal = field(
        default_factory=lambda: _dec("DEFAULT_POCKET_MONEY_WEEKLY", "100")
    )
    food_weekly: Decimal = field(default_factory=lambda: _dec("DEFAULT_FOOD_WEEKLY", "200"))
    # National Insurance is a PERCENTAGE of the base salary (see docs decision D4).
    national_insurance_percent: Decimal = field(
        default_factory=lambda: _dec("DEFAULT_NATIONAL_INSURANCE_PERCENT", "3.6")
    )
    national_insurance_base: str = field(
        default_factory=lambda: os.getenv("DEFAULT_NATIONAL_INSURANCE_BASE", "base_salary")
    )
    health_insurance_monthly: Decimal = field(
        default_factory=lambda: _dec("DEFAULT_HEALTH_INSURANCE_MONTHLY", "280")
    )
    health_insurance_employee_share: Decimal = field(
        default_factory=lambda: _dec("DEFAULT_HEALTH_INSURANCE_EMPLOYEE_SHARE", "0.5")
    )
    # Severance is a PERCENTAGE of the base salary (see docs decision D29).
    severance_percent: Decimal = field(
        default_factory=lambda: _dec("DEFAULT_SEVERANCE_PERCENT", "8.33")
    )
    severance_base: str = field(
        default_factory=lambda: os.getenv("DEFAULT_SEVERANCE_BASE", "base_salary")
    )


class Config:
    """Flask config object (``app.config.from_object(Config)``)."""

    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")

    SQLALCHEMY_DATABASE_URI = resolve_database_url(os.getenv("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

    # Relative log paths are resolved from backend/, independently of the working directory.
    LOG_FILE = os.getenv("LOG_FILE", "logs/carepay.log")
    LOG_MAX_BYTES = _int("LOG_MAX_BYTES", "5242880")
    LOG_BACKUP_COUNT = _int("LOG_BACKUP_COUNT", "5")

    # AI assistant (pluggable; OpenAI first). See docs/06-ai-assistant.md.
    AI_PROVIDER = os.getenv("AI_PROVIDER", "openai")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

    EMPLOYMENT_DEFAULTS = EmploymentDefaults()
