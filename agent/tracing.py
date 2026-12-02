"""Trazas: Langfuse si hay claves y registro local en JSONL como respaldo."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Any

from . import config

_LOCK = threading.Lock()
_initialized = False
_handler: Any | None = None
_client: Any | None = None
_status = "sin inicializar"
_error = ""


def _init_langfuse() -> None:
    global _initialized, _handler, _client, _status, _error
    if _initialized:
        return
    _initialized = True

    if not config.has_langfuse_keys():
        _status = "sin claves; solo trazas locales"
        return

    os.environ.setdefault("LANGFUSE_PUBLIC_KEY", config.LANGFUSE_PUBLIC_KEY)
    os.environ.setdefault("LANGFUSE_SECRET_KEY", config.LANGFUSE_SECRET_KEY)
    os.environ.setdefault("LANGFUSE_BASE_URL", config.LANGFUSE_BASE_URL)

    try:
        from langfuse import get_client
        from langfuse.langchain import CallbackHandler

        _client = get_client()
        _handler = CallbackHandler()
        _status = "activo"
    except Exception as exc:  # pragma: no cover - depende del entorno
        _status = "error de inicialización"
        _error = f"{type(exc).__name__}: {exc}"
        _handler = None
        _client = None


def get_callback_handler() -> Any | None:
    _init_langfuse()
    return _handler


def is_enabled() -> bool:
    _init_langfuse()
    return _handler is not None


def status() -> str:
    _init_langfuse()
    return _status


def error() -> str:
    return _error


def last_trace_id() -> str:
    if not is_enabled():
        return ""
    trace_id = getattr(_handler, "last_trace_id", "")
    return str(trace_id or "")


def trace_url(trace_id: str) -> str:
    if not trace_id:
        return ""
    _init_langfuse()
    if _client is not None and hasattr(_client, "get_trace_url"):
        try:
            return str(_client.get_trace_url(trace_id=trace_id) or "")
        except Exception:
            return ""
    return ""


def flush() -> None:
    if not is_enabled():
        return
    try:
        _client.flush()
    except Exception:
        pass


def flush_async() -> None:
    """Envía las trazas en segundo plano para no retrasar la respuesta."""
    if not is_enabled():
        return

    def _worker() -> None:
        flush()

    threading.Thread(target=_worker, name="langfuse-flush", daemon=True).start()


def auth_check() -> bool | None:
    """Comprueba credenciales de Langfuse. Devuelve None si no está configurado."""
    _init_langfuse()
    if _client is None:
        return None
    try:
        return bool(_client.auth_check())
    except Exception as exc:
        global _error
        _error = f"{type(exc).__name__}: {exc}"
        return False


def shutdown() -> None:
    if _client is not None:
        try:
            _client.shutdown()
        except Exception:
            pass


def _traces_path():
    config.TRACES_DIR.mkdir(parents=True, exist_ok=True)
    return config.TRACES_DIR / "trazas.jsonl"


def log_trace(record: dict[str, Any]) -> None:
    """Guarda un resumen local del turno, haya o no Langfuse."""
    payload = {
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "langfuse": is_enabled(),
        **record,
    }
    with _LOCK:
        with _traces_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def read_traces(limit: int = 20) -> list[dict[str, Any]]:
    path = _traces_path()
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return list(reversed(records[-limit:]))


def read_trace_by_request_id(request_id: str) -> dict[str, Any] | None:
    if not request_id:
        return None
    path = _traces_path()
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("request_id") == request_id:
                return record
    return None
