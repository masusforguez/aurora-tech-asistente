"""Configuración central del proyecto."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DOCS_DIR = BASE_DIR / "data" / "docs"
REGISTRY_DIR = BASE_DIR / "data" / "registro"
DRAFTS_DIR = BASE_DIR / "data" / "salidas" / "borradores"
TRACES_DIR = BASE_DIR / "data" / "trazas"

COMPANY_NAME = "Aurora Tech"
COMPANY_TAGLINE = "Asistente interno de RRHH e IT"
DEFAULT_EMPLOYEE = "Ana García"
EMPLOYEES = ["Ana García", "Luis Pérez", "Marta Ruiz"]

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL", "deepseek/deepseek-v4.1-flash-1017"
).strip()
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_SITE_URL = os.getenv("OPENROUTER_SITE_URL", "https://auroratech.example").strip()
OPENROUTER_APP_NAME = os.getenv("OPENROUTER_APP_NAME", "Aurora Tech Assistant").strip()

LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
LANGFUSE_BASE_URL = (
    os.getenv("LANGFUSE_BASE_URL", "").strip()
    or os.getenv("LANGFUSE_HOST", "").strip()
    or "https://cloud.langfuse.com"
)
HR_DASHBOARD_PASSWORD = os.getenv("HR_DASHBOARD_PASSWORD", "").strip()

REQUIRE_HUMAN_APPROVAL = os.getenv("REQUIRE_HUMAN_APPROVAL", "true").lower() in {
    "1",
    "true",
    "yes",
    "on",
}


def ensure_dirs() -> None:
    """Crea las carpetas de datos si no existen."""
    for path in (DOCS_DIR, REGISTRY_DIR, DRAFTS_DIR, TRACES_DIR):
        path.mkdir(parents=True, exist_ok=True)


def has_llm_key() -> bool:
    key = OPENROUTER_API_KEY
    return bool(key) and "..." not in key and len(key) >= 20


def has_langfuse_keys() -> bool:
    return bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY)
