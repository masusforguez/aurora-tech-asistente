from datetime import datetime, timezone
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agent import agent as agent_module
from agent import tracing as tracing_module
from agent.agent import PendingAction, TurnResult

ROOT = Path(__file__).resolve().parent.parent


def test_la_interfaz_streamlit_renderiza_sin_excepciones():
    at = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=60).run()

    assert not list(at.exception)
    assert at.title[0].value == "¿Qué necesitas resolver?"
    assert any("Aurora Tech" in item.value for item in at.markdown)
    assert len(at.chat_input) == 1
    assert any(button.label == "Nueva conversación" for button in at.button)
    assert {
        "Consultar vacaciones",
        "Pedir vacaciones",
        "Abrir una incidencia",
        "Consultar gastos de viaje",
    }.issubset({button.label for button in at.button})
    assert any(
        selectbox.label == "Empleado que consulta" for selectbox in at.selectbox
    )


def test_acciones_pendientes_se_muestran_junto_al_chat():
    at = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=60)
    at.session_state["pending"] = [
        {
            "name": "preparar_solicitud",
            "args": {"tipo": "vacaciones", "resumen": "20 al 31 de julio"},
            "allowed_decisions": ["approve", "reject"],
        }
    ]
    at.run()

    assert not list(at.exception)
    assert any("Hay acciones pendientes" in item.value for item in at.warning)
    assert any(button.label == "Aprobar todo" for button in at.button)
    assert any(button.label == "Rechazar todo" for button in at.button)
    assert any("Solicitud de RRHH" in item.value for item in at.markdown)


def test_propuesta_pendiente_con_respuesta_vacia_se_muestra_en_el_chat(monkeypatch):
    pending = PendingAction(
        name="registrar_incidencia_ti",
        args={
            "titulo": "Portátil de prueba",
            "descripcion": "No arranca",
            "prioridad": "alta",
            "empleado": "Ana García",
        },
    )
    monkeypatch.setattr(
        agent_module,
        "run_turn",
        lambda thread_id, mensaje, empleado, request_id="": TurnResult(
            answer="", pending=[pending], thread_id=thread_id
        ),
    )

    at = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=60).run()
    at.chat_input[0].set_value("Prepara una incidencia de prueba.")
    at.run()

    assistant_markdown = [
        item.value for item in at.markdown if "Propuesta pendiente" in item.value
    ]
    assert not list(at.exception)
    assert assistant_markdown
    assert any("Portátil de prueba" in item for item in assistant_markdown)
    assert any("No arranca" in item for item in assistant_markdown)
    assert any(button.label == "Aprobar todo" for button in at.button)
    assert any(button.label == "Rechazar todo" for button in at.button)


def test_recupera_respuesta_registrada_que_no_se_mostro(monkeypatch):
    record = {
        "session_id": "thread-pending",
        "request_id": "request-pending",
        "mensaje": "¿Cómo se reembolsan los gastos?",
        "respuesta": "Presenta la solicitud en el portal de Finance.",
        "acciones_pendientes": [],
        "trace_id": "trace-1234",
        "trace_url": "https://example.test/trace-1234",
    }
    monkeypatch.setattr(
        tracing_module,
        "read_trace_by_request_id",
        lambda request_id: record if request_id == "request-pending" else None,
    )

    at = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=60)
    at.session_state["thread_id"] = "thread-pending"
    at.session_state["messages"] = [
        {"role": "user", "content": "¿Cómo se reembolsan los gastos?"}
    ]
    at.session_state["pending_turn"] = {"request_id": "request-pending"}
    at.run()

    assert not list(at.exception)
    assert any(
        "Presenta la solicitud en el portal de Finance." in item.value
        for item in at.markdown
    )
    assert any("trace-1234" in item.value for item in at.markdown)


def test_recupera_sesion_antigua_por_traza_local_reciente(monkeypatch):
    record = {
        "session_id": "thread-legacy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mensaje": "¿Cómo se reembolsan los gastos?",
        "respuesta": "Consulta la política de gastos.",
        "acciones_pendientes": [],
        "trace_id": "trace-legacy",
        "trace_url": "",
    }
    monkeypatch.setattr(
        tracing_module,
        "read_traces",
        lambda limit=20: [record],
    )

    at = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=60)
    at.session_state["thread_id"] = "thread-legacy"
    at.session_state["messages"] = [
        {"role": "user", "content": "¿Cómo se reembolsan los gastos?"}
    ]
    at.run()

    assert not list(at.exception)
    assert any("Consulta la política de gastos." in item.value for item in at.markdown)
