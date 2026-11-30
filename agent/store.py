"""Registro persistente de solicitudes, incidencias y borradores."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config

_LOCK = threading.Lock()

_SOLICITUDES = "solicitudes.jsonl"
_INCIDENCIAS = "incidencias.jsonl"
_CORREOS = "correos.jsonl"


def _ensure_dirs() -> None:
    config.REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _count_lines(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())


def _next_id(prefix: str, path: Path) -> str:
    year = datetime.now().year
    with _LOCK:
        n = _count_lines(path) + 1
    return f"{prefix}-{year}-{n:04d}"


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    _ensure_dirs()
    with _LOCK:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _write_draft(record_id: str, content: str) -> str:
    _ensure_dirs()
    path = config.DRAFTS_DIR / f"{record_id}.md"
    path.write_text(content, encoding="utf-8")
    return str(path.relative_to(config.BASE_DIR)).replace("\\", "/")


def _format_detalles(detalles: str) -> str:
    return detalles.strip() if detalles.strip() else "Sin detalles adicionales."


def create_solicitud(
    tipo: str,
    empleado: str,
    resumen: str,
    detalles: str = "",
) -> dict[str, Any]:
    path = config.REGISTRY_DIR / _SOLICITUDES
    record_id = _next_id("SOL", path)
    record = {
        "id": record_id,
        "tipo": "solicitud",
        "subtipo": tipo,
        "estado": "registrada",
        "empleado": empleado,
        "resumen": resumen,
        "detalles": _format_detalles(detalles),
        "creada_en": _now(),
        "origen": "asistente interno",
    }
    draft = (
        f"# Solicitud {record_id}\n\n"
        f"- **Tipo:** {tipo}\n"
        f"- **Empleado:** {empleado}\n"
        f"- **Resumen:** {resumen}\n"
        f"- **Fecha:** {record['creada_en']}\n"
        f"- **Estado:** registrada\n\n"
        f"## Detalles\n\n{_format_detalles(detalles)}\n\n"
        "## Siguiente paso\n\n"
        "People Ops revisará la solicitud y responderá en un máximo de 5 días laborables.\n"
    )
    record["fichero"] = _write_draft(record_id, draft)
    _append_jsonl(path, record)
    return record


def create_incidencia(
    titulo: str,
    descripcion: str,
    prioridad: str,
    empleado: str,
) -> dict[str, Any]:
    path = config.REGISTRY_DIR / _INCIDENCIAS
    record_id = _next_id("INC", path)
    record = {
        "id": record_id,
        "tipo": "incidencia",
        "subtipo": "it",
        "estado": "abierta",
        "empleado": empleado,
        "titulo": titulo,
        "descripcion": _format_detalles(descripcion),
        "prioridad": prioridad,
        "creada_en": _now(),
        "origen": "asistente interno",
    }
    sla = {
        "critica": "2 horas",
        "alta": "8 horas laborables",
        "media": "2 días laborables",
        "baja": "5 días laborables",
    }.get(prioridad, "según política de IT")
    draft = (
        f"# Incidencia {record_id}\n\n"
        f"- **Título:** {titulo}\n"
        f"- **Prioridad:** {prioridad}\n"
        f"- **Empleado:** {empleado}\n"
        f"- **Fecha:** {record['creada_en']}\n"
        f"- **Estado:** abierta\n\n"
        f"## Descripción\n\n{_format_detalles(descripcion)}\n\n"
        f"## SLA aplicable\n\nRespuesta en {sla}.\n"
    )
    record["fichero"] = _write_draft(record_id, draft)
    _append_jsonl(path, record)
    return record


def create_correo(
    destinatario: str,
    asunto: str,
    cuerpo: str,
    empleado: str,
) -> dict[str, Any]:
    path = config.REGISTRY_DIR / _CORREOS
    record_id = _next_id("MAIL", path)
    record = {
        "id": record_id,
        "tipo": "correo",
        "estado": "borrador",
        "empleado": empleado,
        "destinatario": destinatario,
        "asunto": asunto,
        "cuerpo": cuerpo,
        "creada_en": _now(),
        "origen": "asistente interno",
    }
    draft = (
        f"# Borrador de correo {record_id}\n\n"
        f"**De:** {empleado}\n"
        f"**Para:** {destinatario}\n"
        f"**Asunto:** {asunto}\n\n"
        f"---\n\n{cuerpo.strip()}\n\n"
        "---\n\n"
        "_Este borrador no se ha enviado. Debe revisarse y enviarse manualmente._\n"
    )
    record["fichero"] = _write_draft(record_id, draft)
    _append_jsonl(path, record)
    return record


def _iter_records() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for name in (_SOLICITUDES, _INCIDENCIAS, _CORREOS):
        path = config.REGISTRY_DIR / name
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    records.append(json.loads(line))
    return records


def get_record(referencia: str) -> dict[str, Any] | None:
    ref = referencia.strip().upper()
    if not ref:
        return None
    for record in _iter_records():
        if str(record.get("id", "")).upper() == ref:
            return record
    return None


def recent_records(limit: int = 20) -> list[dict[str, Any]]:
    records = _iter_records()
    records.sort(key=lambda r: r.get("creada_en", ""), reverse=True)
    return records[:limit]
