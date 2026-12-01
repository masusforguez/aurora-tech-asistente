"""Interfaz Streamlit del asistente interno de Aurora Tech."""

from __future__ import annotations

import os

import streamlit as st

st.set_page_config(
    page_title="Aurora Tech | Asistente interno",
    layout="wide",
)

_SECRET_KEYS = [
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "OPENROUTER_SITE_URL",
    "OPENROUTER_APP_NAME",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "LANGFUSE_BASE_URL",
    "REQUIRE_HUMAN_APPROVAL",
]
try:
    for _key in _SECRET_KEYS:
        if _key in st.secrets:
            os.environ.setdefault(_key, str(st.secrets[_key]))
except Exception:
    pass

from agent import agent, config, rag, tracing  # noqa: E402

EXAMPLES = [
    "¿Cuántos días de vacaciones me corresponden y con cuánta antelación debo pedirlas?",
    "Quiero pedir vacaciones del 20 al 31 de julio.",
    "Mi portátil no arranca, registra una incidencia de prioridad alta.",
    "¿Cómo se reembolsan los gastos de un viaje de trabajo?",
    "Consulta el estado de la última incidencia registrada.",
    "Redacta un correo a mi responsable pidiendo teletrabajo los martes.",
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
        )
        answer = result.answer or _fallback(result)
        if result.pending:
            answer += "\n\nHay más acciones pendientes. Revísalas abajo."
        _append("assistant", answer + _trace_suffix(result))
        st.session_state.pending = [p.to_dict() for p in result.pending]
    except Exception as exc:  # noqa: BLE001
        _append("assistant", f"**Error:** {exc}")
    st.rerun()


def _reset() -> None:
    st.session_state.thread_id = agent.new_thread_id()
    st.session_state.messages = []
    st.session_state.pending = []
    st.rerun()


def _run_message(message: str) -> None:
    if st.session_state.pending:
        _append(
            "assistant",
            "Antes de continuar, revisa las **acciones pendientes** de esta "
            "conversación y apruébalas o recházalas.",
        )
        return

    _append("user", message)
    try:
        result = agent.run_turn(
            st.session_state.thread_id, message, st.session_state.empleado
        )
        answer = result.answer or _fallback(result)
        _append("assistant", answer + _trace_suffix(result))
        st.session_state.pending = [p.to_dict() for p in result.pending]
    except Exception as exc:  # noqa: BLE001
        _append("assistant", f"**Error:** {exc}")


_init_state()

st.markdown(
    """
    <style>
    [data-testid="stMainBlockContainer"] {
        max-width: 900px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }
    [data-testid="stButton"] > button {
        min-height: 44px;
    }
    [data-testid="stChatInputSubmitButton"],
    [data-testid="stExpandSidebarButton"],
    [data-testid="stMainMenuButton"],
    [data-testid="stBaseButton-header"] {
        min-width: 44px;
        min-height: 44px;
    }
    :focus-visible {
        outline: 3px solid #0e6763 !important;
        outline-offset: 3px;
    }
    @media (max-width: 640px) {
        [data-testid="stMainBlockContainer"] {
            padding: 1.25rem 1rem 2rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Aurora Tech")
st.caption(
    "Asistente interno de RRHH e IT. Las acciones solo se registran después de tu "
    "aprobación."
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

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if st.session_state.pending:
    st.warning(
        "Hay acciones pendientes. No se registrará nada hasta que las revises y "
        "apruebes."
    )
    st.markdown(_pending_markdown(st.session_state.pending))
    col_ok, col_no = st.columns(2)
    if col_ok.button("Aprobar todo", type="primary", use_container_width=True):
        _decide("approve")
    if col_no.button("Rechazar todo", use_container_width=True):
        _decide("reject")

if not st.session_state.messages:
    st.markdown("## ¿Qué necesitas resolver?")
    st.caption("Elige un tema o escribe tu propia pregunta.")
    for row_start in (0, 2):
        columns = st.columns(2)
        for column, (index, (label, message)) in zip(
            columns,
            enumerate(SUGGESTIONS[row_start : row_start + 2], start=row_start),
        ):
            with column:
                if st.button(
                    label,
                    key=f"suggestion_{index}",
                    use_container_width=True,
                ):
                    _run_message(message)
                    st.rerun()

if prompt := st.chat_input("Escribe tu consulta…"):
    _run_message(prompt)
    st.rerun()
