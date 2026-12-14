"""Interfaz Streamlit del asistente interno de Aurora Tech."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone

import streamlit as st

from agent import agent, config, rag, store, tracing  # noqa: E402

_REQUEST_ID_PATTERN = re.compile(r"\bSOL-\d{4}-\d{4}\b", re.IGNORECASE)
_PENDING_REQUEST_STATES = {"registrada", "pendiente_revision"}
_REVIEWED_REQUEST_STATES = {"aprobada", "rechazada"}

EXAMPLES = [
    "¿Cuántos días de vacaciones me corresponden y con cuánta antelación debo pedirlas?",
    "Quiero pedir vacaciones del 20 al 31 de julio.",
    "Mi portátil no arranca, registra una incidencia de prioridad alta.",
    "¿Cómo se reembolsan los gastos de un viaje de trabajo?",
    "Consulta el estado de la última incidencia registrada.",
    "Redacta un correo a mi responsable (responsable@auroratech.local) pidiendo teletrabajo los martes.",
]

SUGGESTIONS = [
    ("Consultar vacaciones", EXAMPLES[0]),
    ("Pedir vacaciones", EXAMPLES[1]),
    ("Abrir una incidencia", EXAMPLES[2]),
    ("Consultar gastos de viaje", EXAMPLES[3]),
]


def _init_state() -> None:
    st.session_state.setdefault("thread_id", agent.new_thread_id())
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("pending", [])
    st.session_state.setdefault("pending_turn", None)
    if "empleado" not in st.session_state:
        st.session_state.empleado = config.DEFAULT_EMPLOYEE


def _append(role: str, content: str) -> None:
    st.session_state.messages.append({"role": role, "content": content})


def _trace_suffix(result) -> str:
    if getattr(result, "trace_url", ""):
        return (
            f"\n\n_Traza Langfuse: "
            f"[{result.trace_id[:8]}]({result.trace_url})_"
        )
    if getattr(result, "trace_id", ""):
        return f"\n\n_Traza local: `{result.trace_id}`"
    return ""


def _trace_suffix_from_record(record: dict) -> str:
    trace_id = record.get("trace_id", "") or ""
    trace_url = record.get("trace_url", "") or ""
    if trace_url:
        return f"\n\n_Traza Langfuse: [{trace_id[:8]}]({trace_url})_"
    if trace_id:
        return f"\n\n_Traza local: `{trace_id}`"
    return ""


def _legacy_completed_trace(message: str) -> dict | None:
    now = datetime.now(timezone.utc)
    for record in tracing.read_traces(limit=100):
        if (
            record.get("session_id") != st.session_state.thread_id
            or record.get("mensaje") != message
            or not record.get("respuesta")
            or record.get("acciones_pendientes")
        ):
            continue
        try:
            created_at = datetime.fromisoformat(
                record.get("timestamp", "").replace("Z", "+00:00")
            )
        except ValueError:
            continue
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        age = now - created_at.astimezone(timezone.utc)
        if timedelta(0) <= age <= timedelta(minutes=5):
            return record
    return None


def _recover_unrendered_turn() -> None:
    messages = st.session_state.messages
    if not messages or messages[-1].get("role") != "user":
        return

    pending_turn = st.session_state.pending_turn
    if pending_turn:
        record = tracing.read_trace_by_request_id(
            pending_turn.get("request_id", "")
        )
    else:
        record = _legacy_completed_trace(messages[-1].get("content", ""))

    if (
        not record
        or record.get("session_id") != st.session_state.thread_id
        or not record.get("respuesta")
        or record.get("acciones_pendientes")
    ):
        return

    _append(
        "assistant",
        record["respuesta"] + _trace_suffix_from_record(record),
    )
    st.session_state.pending = []
    st.session_state.pending_turn = None


def _sync_reviewed_solicitudes() -> None:
    reported = st.session_state.setdefault("solicitud_statuses", {})
    references = {
        reference.upper()
        for message in st.session_state.messages
        for reference in _REQUEST_ID_PATTERN.findall(str(message.get("content", "")))
    }

    for reference in sorted(references):
        record = store.get_record(reference)
        if (
            record is None
            or record.get("tipo") != "solicitud"
            or record.get("empleado") != st.session_state.empleado
        ):
            continue

        status = record.get("estado")
        if status in _PENDING_REQUEST_STATES:
            reported[reference] = status
            continue
        if status not in _REVIEWED_REQUEST_STATES or reported.get(reference) == status:
            continue

        _append(
            "assistant",
            f"**Actualización de estado:** la solicitud `{reference}` figura como "
            f"**{status}** en el área RRHH. La respuesta inicial se generó antes "
            "de esta revisión; el registro no confirma el saldo de vacaciones ni "
            "otras validaciones externas.",
        )
        reported[reference] = status


def _pending_markdown(pending: list[dict]) -> str:
    labels = {
        "preparar_solicitud": "Solicitud de RRHH",
        "registrar_incidencia_ti": "Incidencia de IT",
        "guardar_borrador_correo": "Borrador de correo",
    }
    lines: list[str] = []
    for i, action in enumerate(pending, start=1):
        name = action.get("name", "")
        lines.append(f"{i}. **{labels.get(name, 'Acción pendiente')}**")
        for key, value in (action.get("args") or {}).items():
            lines.append(f"   - **{key}:** {value}")
    return "\n".join(lines)


def _fallback(result) -> str:
    if result.has_pending:
        return (
            "He preparado la acción. Revísala abajo y apruébala o recházala "
            "antes de que se registre."
        )
    return "No he podido generar una respuesta. Inténtalo de nuevo."


def _assistant_response(result) -> tuple[str, list[dict]]:
    pending = [action.to_dict() for action in result.pending]
    answer = result.answer.strip()
    if pending:
        answer = answer or (
            "He preparado una propuesta. No se registrará hasta que la revises "
            "y decidas si la apruebas."
        )
        answer += (
            "\n\n**Propuesta pendiente de aprobación (todavía no registrada):**\n\n"
            f"{_pending_markdown(pending)}"
        )
    else:
        answer = answer or _fallback(result)
    return answer, pending


def _decide(decision: str) -> None:
    pending = st.session_state.pending
    if not pending:
        return

    decisions = []
    for action in pending:
        allowed = action.get("allowed_decisions", ["approve", "reject"])
        if decision == "approve" and "approve" in allowed:
            decisions.append({"type": "approve"})
        elif decision == "reject" and "reject" in allowed:
            decisions.append(
                {
                    "type": "reject",
                    "message": (
                        "El usuario ha rechazado esta acción. No la ejecutes ni la "
                        "reintentes; ofrece una alternativa si tiene sentido."
                    ),
                }
            )
        else:
            decisions.append({"type": "reject"})

    request_id = uuid.uuid4().hex
    st.session_state.pending_turn = {"request_id": request_id}
    _append(
        "user",
        "Apruebo las acciones pendientes."
        if decision == "approve"
        else "Rechazo las acciones pendientes.",
    )
    try:
        result = agent.resume_turn(
            st.session_state.thread_id,
            decisions,
            st.session_state.empleado,
            decision_label=decision,
            request_id=request_id,
        )
        answer, pending = _assistant_response(result)
        _append("assistant", answer + _trace_suffix(result))
        st.session_state.pending = pending
        st.session_state.pending_turn = None
    except Exception as exc:  # noqa: BLE001
        _append("assistant", f"**Error:** {exc}")
        st.session_state.pending_turn = None
    st.rerun()


def _reset() -> None:
    st.session_state.thread_id = agent.new_thread_id()
    st.session_state.messages = []
    st.session_state.pending = []
    st.session_state.pending_turn = None
    st.rerun()


def _run_message(message: str) -> None:
    if st.session_state.pending:
        _append(
            "assistant",
            "Antes de continuar, revisa las **acciones pendientes** de esta "
            "conversación y apruébalas o recházalas.",
        )
        return

    request_id = uuid.uuid4().hex
    st.session_state.pending_turn = {"request_id": request_id}
    _append("user", message)
    try:
        result = agent.run_turn(
            st.session_state.thread_id,
            message,
            st.session_state.empleado,
            request_id=request_id,
        )
        answer, pending = _assistant_response(result)
        _append("assistant", answer + _trace_suffix(result))
        st.session_state.pending = pending
        st.session_state.pending_turn = None
    except Exception as exc:  # noqa: BLE001
        _append("assistant", f"**Error:** {exc}")
        st.session_state.pending_turn = None


_init_state()
_recover_unrendered_turn()
_sync_reviewed_solicitudes()

st.markdown(
    """
    <style>
    .stApp,
    [data-testid="stAppViewContainer"] {
        background-color: #111315;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 960px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }
    .brand-banner {
        align-items: center;
        background: #111c2a;
        border: 1px solid #303a47;
        border-left: 5px solid #aa925c;
        border-radius: 17px;
        color: #e6e2d9;
        display: flex;
        gap: 1rem;
        margin-bottom: 1.75rem;
        margin-top: 0.4rem;
        min-height: 104px;
        overflow: visible;
        padding: 1.1rem 1.35rem;
    }
    .brand-mark {
        align-items: center;
        background: #1a2838;
        border: 1px solid #67583b;
        border-radius: 15px;
        display: flex;
        flex: 0 0 68px;
        height: 68px;
        justify-content: center;
        overflow: visible;
        width: 68px;
    }
    .brand-mark svg {
        display: block;
        height: 50px;
        overflow: visible;
        width: 50px;
    }
    .brand-copy {
        min-width: 0;
    }
    .brand-name {
        color: #eeeae2;
        font-size: 1.25rem;
        font-weight: 700;
        line-height: 1.25;
    }
    .brand-tagline {
        color: #a9adb2;
        font-size: 0.9rem;
        margin-top: 0.25rem;
    }
    .brand-context {
        background: #1b2735;
        border: 1px solid #5b503a;
        border-radius: 8px;
        color: #c4b183;
        font-size: 0.85rem;
        margin-left: auto;
        padding: 0.45rem 0.7rem;
        white-space: nowrap;
    }
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child {
        background-color: #0b0d10;
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] summary,
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        color: #d9d7d1 !important;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] {
        border-color: #343638;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"]:hover {
        border-color: #716142;
    }
    [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
        background: #171a1e;
        border-color: #34373b;
        color: #dedbd4;
    }
    [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {
        background: #1b2532;
        border-color: #8c784d;
        color: #f3efe7;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: #171a1e;
        border-color: #34373b;
        color: #dedbd4;
    }
    [data-testid="stMainBlockContainer"] h1,
    [data-testid="stMainBlockContainer"] h2 {
        color: #e9e5dc;
    }
    [data-testid="stMainBlockContainer"] h2 {
        border-bottom: 1px solid #423a2b;
        padding-bottom: 0.4rem;
    }
    [data-testid="stButton"] > button {
        min-height: 44px;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-secondary"] {
        background: #1c1e21;
        border: 1px solid #36383b;
        border-left: 4px solid #796845;
        border-radius: 11px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
        color: #e1ded7;
        font-weight: 600;
        transition:
            background-color 160ms ease,
            border-color 160ms ease,
            transform 160ms ease;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-secondary"]:hover {
        background: #252930;
        border-color: #9b8555;
        transform: translateY(-1px);
    }
    [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-primary"] {
        background: #8f794b;
        border-color: #8f794b;
        color: #141516;
    }
    [data-testid="stChatInput"] {
        background-color: #1c1e21;
        border-color: #36383b;
    }
    [data-testid="stChatInputSubmitButton"],
    [data-testid="stExpandSidebarButton"],
    [data-testid="stMainMenuButton"],
    [data-testid="stBaseButton-header"] {
        min-width: 44px;
        min-height: 44px;
    }
    :focus-visible {
        outline: 3px solid #aa925c !important;
        outline-offset: 3px;
    }
    @media (max-width: 640px) {
        [data-testid="stMainBlockContainer"] {
            padding: 1.5rem 1rem 2rem;
        }
        .brand-banner {
            display: grid;
            gap: 0.65rem 0.75rem;
            grid-template-areas:
                "mark copy"
                ". context";
            grid-template-columns: 58px minmax(0, 1fr);
            padding: 0.9rem;
        }
        .brand-mark {
            flex: none;
            grid-area: mark;
            height: 58px;
            width: 58px;
        }
        .brand-mark svg {
            height: 44px;
            width: 44px;
        }
        .brand-copy {
            grid-area: copy;
        }
        .brand-context {
            grid-area: context;
            justify-self: start;
            margin-left: 0;
            white-space: normal;
        }
    }
    @media (prefers-reduced-motion: reduce) {
        [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-secondary"] {
            transition: none;
            transform: none;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="brand-banner">
        <div class="brand-mark" role="img" aria-label="Corona de Aurora Tech">
            <svg viewBox="0 0 64 64" aria-hidden="true">
                <path d="M12 45 8 23l14 11 10-19 10 19 14-11-4 22H12Z"
                      fill="#aa925c"/>
                <path d="M16 50h32" fill="none" stroke="#c4b183"
                      stroke-linecap="round" stroke-width="4"/>
                <circle cx="8" cy="21" r="3" fill="#a9adb2"/>
                <circle cx="32" cy="12" r="3" fill="#a9adb2"/>
                <circle cx="56" cy="21" r="3" fill="#a9adb2"/>
            </svg>
        </div>
        <div class="brand-copy">
            <div class="brand-name">Aurora Tech</div>
            <div class="brand-tagline">Personas y tecnología</div>
        </div>
        <div class="brand-context">Asistencia interna</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.title("Asistencia interna" if st.session_state.messages else "¿Qué necesitas resolver?")
st.caption(
    "Consulta políticas, prepara solicitudes y recibe ayuda de IT. Las acciones se "
    "registran solo después de tu aprobación."
)

with st.sidebar:
    st.selectbox(
        "Empleado que consulta",
        options=config.EMPLOYEES,
        key="empleado",
    )
    if st.button("Nueva conversación", use_container_width=True):
        _reset()

    with st.expander("Diagnóstico"):
        st.caption(f"Modelo: `{config.OPENROUTER_MODEL}`")
        st.caption(f"Langfuse: {tracing.status()}")
        if not tracing.is_enabled():
            st.caption("Trazas locales en `data/trazas/trazas.jsonl`.")

    with st.expander("Trazas recientes"):
        traces = tracing.read_traces(10)
        if traces:
            st.dataframe(
                [
                    {
                        "Hora": t.get("timestamp", ""),
                        "Empleado": t.get("empleado", ""),
                        "Mensaje": (t.get("mensaje", "") or "")[:60],
                        "Herramientas": ", ".join(t.get("herramientas", []) or []),
                        "Trace ID": t.get("trace_id", "") or "(local)",
                    }
                    for t in traces
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption("Sin trazas todavía.")

    with st.expander("Documentos disponibles"):
        st.markdown(rag.documents_as_markdown())

prompt = st.chat_input("Escribe tu consulta…")
if prompt:
    _run_message(prompt)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

has_pending_reply = any(
    message.get("role") == "assistant"
    and "Propuesta pendiente de aprobación" in message.get("content", "")
    for message in st.session_state.messages
)
if st.session_state.pending and not has_pending_reply:
    with st.chat_message("assistant"):
        st.markdown(
            "He preparado una propuesta. No se registrará hasta que la revises y "
            "decidas si la apruebas.\n\n"
            "**Propuesta pendiente de aprobación (todavía no registrada):**\n\n"
            + _pending_markdown(st.session_state.pending)
        )

if st.session_state.pending:
    st.warning(
        "Hay acciones pendientes. No se registrará nada hasta que las revises y "
        "apruebes."
    )
    col_ok, col_no = st.columns(2)
    if col_ok.button("Aprobar todo", type="primary", use_container_width=True):
        _decide("approve")
    if col_no.button("Rechazar todo", use_container_width=True):
        _decide("reject")

if not st.session_state.messages:
    st.caption("Empieza por un tema frecuente o escribe tu consulta.")
    for category, suggestions in (
        ("Personas", SUGGESTIONS[:2]),
        ("Tecnología y viajes", SUGGESTIONS[2:]),
    ):
        st.markdown(f"## {category}")
        columns = st.columns(2)
        for column, (index, (label, message)) in zip(
            columns,
            enumerate(
                suggestions,
                start=0 if category == "Personas" else 2,
            ),
        ):
            with column:
                if st.button(
                    label,
                    key=f"suggestion_{index}",
                    use_container_width=True,
                ):
                    _run_message(message)
                    st.rerun()
