"""Crea el Space público de Hugging Face, sube el proyecto y configura los secrets.

Uso:
  1. Crea un token Write en https://huggingface.co/settings/tokens
  2. Guárdalo en `.hf_token` (una sola línea, sin comillas).
  3. Ejecuta: python scripts/deploy_hf.py

El script no imprime ningún valor secreto.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv  # noqa: E402
from huggingface_hub import HfApi  # noqa: E402

load_dotenv(ROOT / ".env")

SPACE_NAME = os.getenv("HF_SPACE_NAME", "aurora-tech-asistente")

SPACE_FRONTMATTER = """---
title: Aurora Tech Assistant
emoji: 🤖
colorFrom: indigo
colorTo: blue
sdk: gradio
sdk_version: 6.32.0
python_version: "3.12"
app_file: app.py
pinned: false
---

"""

SECRET_KEYS = [
    "OPENROUTER_API_KEY",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
]
VARIABLE_KEYS = [
    "OPENROUTER_MODEL",
    "OPENROUTER_SITE_URL",
    "OPENROUTER_APP_NAME",
    "LANGFUSE_BASE_URL",
    "REQUIRE_HUMAN_APPROVAL",
]

IGNORE_PATTERNS = [
    ".git/**",
    ".gitignore",
    "README.md",
    ".venv/**",
    "__pycache__/**",
    "**/__pycache__/**",
    ".pytest_cache/**",
    ".ruff_cache/**",
    ".mypy_cache/**",
    ".commandcode/**",
    ".env",
    ".github_token",
    ".hf_token",
    "*.log",
    "tests/**",
    "requirements-dev.txt",
    "data/registro/*.jsonl",
    "data/salidas/borradores/*.md",
    "data/trazas/*.jsonl",
]


def _read_token() -> str:
    path = ROOT / ".hf_token"
    if not path.exists():
        raise SystemExit(
            "Falta .hf_token. Crea un token Write en "
            "https://huggingface.co/settings/tokens y guárdalo en .hf_token."
        )
    token = path.read_text(encoding="utf-8").strip()
    if not token:
        raise SystemExit(".hf_token está vacío.")
    return token


def _collect_env(keys: list[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for key in keys:
        value = os.getenv(key, "").strip()
        if value:
            values[key] = value
    return values


def _wait_for_space(api: HfApi, repo_id: str, attempts: int = 90) -> str:
    last_stage = ""
    for attempt in range(attempts):
        try:
            runtime = api.get_space_runtime(repo_id)
            stage = str(getattr(runtime, "stage", "UNKNOWN"))
        except Exception as exc:  # noqa: BLE001
            stage = f"ERROR_CONSULTANDO:{type(exc).__name__}"
        if stage != last_stage:
            print(f"  estado: {stage}")
            last_stage = stage
        if stage in {"RUNNING", "BUILD_ERROR", "CONFIG_ERROR", "RUNTIME_ERROR", "STOPPED"}:
            return stage
        time.sleep(10)
    return last_stage


def main() -> int:
    token = _read_token()
    api = HfApi(token=token)

    me = api.whoami(token=token)
    username = me.get("name") or me.get("user")
    repo_id = f"{username}/{SPACE_NAME}"

    secrets = _collect_env(SECRET_KEYS)
    variables = _collect_env(VARIABLE_KEYS)
    if "OPENROUTER_API_KEY" not in secrets:
        raise SystemExit("Falta OPENROUTER_API_KEY en .env.")

    print(f"Usuario HF: {username}")
    print(f"Space: {repo_id}")
    print(f"Secrets a configurar: {', '.join(secrets)}")
    print(f"Variables a configurar: {', '.join(variables) or '(ninguna)'}")

    api.create_repo(
        repo_id=repo_id,
        repo_type="space",
        space_sdk="gradio",
        private=False,
        exist_ok=True,
    )
    print("Repositorio del Space creado o ya existente.")

    for key, value in secrets.items():
        api.add_space_secret(repo_id, key, value)
        print(f"  secret configurado: {key}")
    for key, value in variables.items():
        api.add_space_variable(repo_id, key, value)
        print(f"  variable configurada: {key}")

    print("Subiendo archivos...")
    api.upload_folder(
        repo_id=repo_id,
        repo_type="space",
        folder_path=str(ROOT),
        ignore_patterns=IGNORE_PATTERNS,
        commit_message="Desplegar asistente interno de Aurora Tech",
    )
    print("Archivos subidos.")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    api.upload_file(
        path_or_fileobj=(SPACE_FRONTMATTER + readme).encode("utf-8"),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="space",
        commit_message="Configurar metadatos del Space",
    )
    print("README del Space generado con el frontmatter de Hugging Face.")

    url = f"https://huggingface.co/spaces/{repo_id}"
    print(f"Space: {url}")
    print("Esperando a que termine el build...")
    stage = _wait_for_space(api, repo_id)
    print(f"Estado final: {stage}")
    if stage != "RUNNING":
        print(f"Revisa los logs: {url}/logs")
        return 1
    print(f"Space funcionando: {url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
