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
    .stApp,
    [data-testid="stAppViewContainer"] {
        background-color: #0b111b;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 960px;
        padding-top: 1.5rem;
        padding-bottom: 3rem;
    }
    .brand-banner {
        align-items: center;
        background: #111c2a;
        border: 1px solid #26384b;
        border-left: 5px solid #a88d58;
        border-radius: 17px;
        color: #e3eaf2;
        display: flex;
        gap: 1rem;
        margin-bottom: 1.75rem;
        padding: 1.1rem 1.35rem;
    }
    .brand-mark {
        align-items: center;
        background: #19293a;
        border: 1px solid #34495e;
        border-radius: 15px;
        display: flex;
        flex: 0 0 60px;
        height: 60px;
        justify-content: center;
        width: 60px;
    }
    .brand-mark svg {
        height: 44px;
        width: 44px;
    }
    .brand-copy {
        min-width: 0;
    }
    .brand-name {
        color: #e8edf3;
        font-size: 1.25rem;
        font-weight: 700;
        line-height: 1.25;
    }
    .brand-tagline {
        color: #a7b5c5;
        font-size: 0.9rem;
        margin-top: 0.25rem;
    }
    .brand-context {
        background: #1a2a3a;
        border: 1px solid #34495b;
        border-radius: 8px;
        color: #b6d0ce;
        font-size: 0.85rem;
        margin-left: auto;
        padding: 0.45rem 0.7rem;
        white-space: nowrap;
    }
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child {
        background-color: #080e17;
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] summary,
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        color: #d6e0ea !important;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] {
        border-color: #283749;
    }
    [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
        background: #111c2a;
        border-color: #2a3b4e;
        color: #dce5ef;
    }
    [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {
        background: #182638;
        border-color: #43586b;
        color: #f0f4f8;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: #111c2a;
        border-color: #2a3b4e;
        color: #dce5ef;
    }
    [data-testid="stMainBlockContainer"] h1,
    [data-testid="stMainBlockContainer"] h2 {
        color: #e3eaf2;
    }
    [data-testid="stButton"] > button {
        min-height: 44px;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-secondary"] {
        background: #121d2b;
        border: 1px solid #2a394b;
        border-left: 4px solid #4b8c89;
        border-radius: 11px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
        color: #dce5ef;
        font-weight: 600;
        transition:
            background-color 160ms ease,
            border-color 160ms ease,
            transform 160ms ease;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-secondary"]:hover {
        background: #192838;
        border-color: #466766;
        transform: translateY(-1px);
    }
    [data-testid="stMainBlockContainer"] [data-testid="stBaseButton-primary"] {
        background: #397875;
        border-color: #397875;
        color: #ffffff;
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
            padding: 1rem 1rem 2rem;
        }
        .brand-banner {
            gap: 0.75rem;
            padding: 0.9rem;
        }
        .brand-mark {
            flex-basis: 52px;
            height: 52px;
            width: 52px;
        }
        .brand-mark svg {
            height: 40px;
            width: 40px;
        }
        .brand-context {
            margin-left: 60px;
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
                      fill="#a88d58"/>
                <path d="M16 50h32" fill="none" stroke="#d0b779"
                      stroke-linecap="round" stroke-width="4"/>
                <circle cx="8" cy="21" r="3" fill="#5f9a97"/>
                <circle cx="32" cy="12" r="3" fill="#5f9a97"/>
                <circle cx="56" cy="21" r="3" fill="#5f9a97"/>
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

if prompt := st.chat_input("Escribe tu consulta…"):
    _run_message(prompt)
    st.rerun()
