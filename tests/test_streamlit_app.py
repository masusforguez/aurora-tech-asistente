from pathlib import Path

from streamlit.testing.v1 import AppTest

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
