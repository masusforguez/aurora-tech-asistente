"""Herramientas que el agente puede invocar."""

from __future__ import annotations

import json
from typing import Literal

from langchain_core.tools import tool

from . import rag, store


@tool
def buscar_documentos(consulta: str, max_resultados: int = 4) -> str:
    """Busca en la documentación interna de Aurora Tech (RRHH, IT, viajes, seguridad).

    Úsala siempre que la pregunta dependa de una política, procedimiento o dato
    documentado. Devuelve fragmentos con su documento y sección para poder citar.
    """
    hits = rag.search(consulta, k=max(1, min(int(max_resultados), 8)))
    return rag.format_hits(hits)


@tool
def listar_documentos() -> str:
    """Lista los documentos internos disponibles y sus secciones."""
    docs = rag.list_documents()
    if not docs:
        return "No hay documentación interna cargada."
    return "\n".join(
        f"- {doc}: " + ", ".join(sections) for doc, sections in docs.items()
    )


@tool
def consultar_estado(referencia: str) -> str:
    """Consulta el estado de una solicitud (SOL-...), incidencia (INC-...) o correo (MAIL-...).

    La referencia debe ser el identificador completo que se devolvió al registrarlo.
    """
    record = store.get_record(referencia)
    if record is None:
        return (
            f"No existe ningún registro con la referencia '{referencia}'. "
            "Comprueba el identificador o indica al usuario que no se encuentra."
        )
    return json.dumps(record, ensure_ascii=False, indent=2)


@tool
def preparar_solicitud(
    tipo: Literal["vacaciones", "teletrabajo", "gasto", "formacion", "otro"],
    empleado: str,
    resumen: str,
    detalles: str = "",
) -> str:
    """Prepara y registra una solicitud de RRHH para un empleado.

    Requiere aprobación humana antes de ejecutarse. Usa esta herramienta solo
    cuando tengas el tipo, el empleado y un resumen claro de lo que se solicita.
    Devuelve el identificador SOL-AAAA-NNNN y la ruta del borrador.
    """
    record = store.create_solicitud(
        tipo=tipo,
        empleado=empleado,
        resumen=resumen,
        detalles=detalles,
    )
    return (
        f"Solicitud enviada a revisión de RR. HH. con el identificador {record['id']}. "
        f"Borrador guardado en {record['fichero']}. "
        "RR. HH. responderá en un máximo de 5 días laborables."
    )


@tool
def registrar_incidencia_ti(
    titulo: str,
    descripcion: str,
    prioridad: Literal["baja", "media", "alta", "critica"],
    empleado: str,
) -> str:
    """Registra una incidencia en el sistema de soporte de IT.

    Requiere aprobación humana antes de ejecutarse. La prioridad debe ser una de
    baja, media, alta o critica. Devuelve el identificador INC-AAAA-NNNN.
    """
    record = store.create_incidencia(
        titulo=titulo,
        descripcion=descripcion,
        prioridad=prioridad,
        empleado=empleado,
    )
    return (
        f"Incidencia registrada con el identificador {record['id']} "
        f"(prioridad {prioridad}). Ficha guardada en {record['fichero']}."
    )


@tool
def guardar_borrador_correo(
    destinatario: str,
    asunto: str,
    cuerpo: str,
    empleado: str = "Ana García",
) -> str:
    """Guarda un borrador de correo para que una persona lo revise y lo envíe.

    Requiere aprobación humana antes de ejecutarse. No envía nada por sí misma:
    escribe un fichero Markdown con el contenido del correo.
    """
    record = store.create_correo(
        destinatario=destinatario,
        asunto=asunto,
        cuerpo=cuerpo,
        empleado=empleado,
    )
    return (
        f"Borrador de correo guardado con el identificador {record['id']} "
        f"en {record['fichero']}. No se ha enviado nada; debe revisarlo una persona."
    )


TOOLS = [
    buscar_documentos,
    listar_documentos,
    consultar_estado,
    preparar_solicitud,
    registrar_incidencia_ti,
    guardar_borrador_correo,
]
