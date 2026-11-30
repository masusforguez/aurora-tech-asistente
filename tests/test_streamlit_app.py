from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


def test_la_interfaz_streamlit_renderiza_sin_excepciones():
    at = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=60).run()

    assert not list(at.exception)
    assert at.title[0].value.startswith("🤖 Aurora Tech")
    assert len(at.chat_input) == 1
    assert any(button.label == "Nueva conversación" for button in at.button)
    assert any(
        selectbox.label == "Empleado que consulta" for selectbox in at.selectbox
    )
