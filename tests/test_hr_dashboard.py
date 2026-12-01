from pathlib import Path

from streamlit.testing.v1 import AppTest

from agent import config, store

ROOT = Path(__file__).resolve().parent.parent
HR_PAGE = ROOT / "pages" / "2_RRHH.py"


def test_rrhh_no_expone_solicitudes_sin_password(monkeypatch):
    monkeypatch.setattr(config, "HR_DASHBOARD_PASSWORD", "")
    monkeypatch.setattr(
        store,
        "list_solicitudes",
        lambda: (_ for _ in ()).throw(AssertionError("No debe leer solicitudes")),
    )

    at = AppTest.from_file(HR_PAGE).run()

    assert not list(at.exception)
    assert any("bloqueada" in item.value.lower() for item in at.error)
    assert not any("Solicitud" in item.value for item in at.markdown)


def test_rrhh_muestra_solicitudes_a_una_sesion_autenticada(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(config, "HR_DASHBOARD_PASSWORD", "test-password")
    monkeypatch.setattr(config, "REGISTRY_DIR", tmp_path / "registro")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "borradores")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    request = store.create_solicitud(
        tipo="vacaciones",
        empleado="Ana García",
        resumen="Vacaciones el 4 de enero",
        detalles="Un día laborable.",
    )

    at = AppTest.from_file(HR_PAGE)
    at.session_state["rrhh_authenticated"] = True
    at.run()

    assert not list(at.exception)
    assert any("Bandeja de RR. HH." in item.value for item in at.title)
    assert any(request["id"] in item.value for item in at.selectbox)
    assert any("Un día laborable." in item.value for item in at.text)


def test_rrhh_aprueba_solicitud_desde_la_bandeja(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "HR_DASHBOARD_PASSWORD", "test-password")
    monkeypatch.setattr(config, "REGISTRY_DIR", tmp_path / "registro")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "borradores")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    request = store.create_solicitud(
        tipo="gasto",
        empleado="Luis Pérez",
        resumen="Taxi desde el aeropuerto",
    )

    at = AppTest.from_file(HR_PAGE)
    at.session_state["rrhh_authenticated"] = True
    at.run()
    at.text_input[0].set_value("María de RRHH")
    at.text_area[0].set_value("Justificante revisado.")
    next(
        button
        for button in at.button
        if button.label == "Aprobar solicitud"
    ).click()
    at.run()

    reviewed = store.get_record(request["id"])
    assert not list(at.exception)
    assert reviewed is not None
    assert reviewed["estado"] == "aprobada"
    assert reviewed["revisada_por"] == "María de RRHH"
    assert reviewed["comentario_revision"] == "Justificante revisado."


def test_rrhh_login_con_password_configurada(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "HR_DASHBOARD_PASSWORD", "test-password")
    monkeypatch.setattr(config, "REGISTRY_DIR", tmp_path / "registro")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "borradores")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    request = store.create_solicitud(
        tipo="formacion",
        empleado="Marta Ruiz",
        resumen="Curso de seguridad",
    )

    at = AppTest.from_file(HR_PAGE).run()
    at.text_input[0].set_value("test-password")
    next(button for button in at.button if button.label == "Entrar").click()
    at.run()

    assert not list(at.exception)
    assert any(request["id"] in item.value for item in at.selectbox)
