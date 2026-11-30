import json

import pytest

from agent import config, store


@pytest.fixture
def almacen_temporal(tmp_path, monkeypatch):
    registry = tmp_path / "registro"
    drafts = tmp_path / "salidas" / "borradores"
    monkeypatch.setattr(config, "REGISTRY_DIR", registry)
    monkeypatch.setattr(config, "DRAFTS_DIR", drafts)
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    return tmp_path


def test_crear_solicitud_genera_id_fichero_y_registro(almacen_temporal):
    record = store.create_solicitud(
        tipo="vacaciones",
        empleado="Ana García",
        resumen="Vacaciones del 20 al 31 de julio",
        detalles="10 días laborables",
    )

    assert record["id"].startswith("SOL-")
    assert record["estado"] == "registrada"
    assert record["empleado"] == "Ana García"

    draft = almacen_temporal / record["fichero"]
    assert draft.exists()
    assert "SOL-" in draft.read_text(encoding="utf-8")

    registry = almacen_temporal / "registro" / "solicitudes.jsonl"
    lines = registry.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["id"] == record["id"]


def test_consultar_estado_encuentra_la_incidencia(almacen_temporal):
    record = store.create_incidencia(
        titulo="El portátil no arranca",
        descripcion="Pantalla negra al encender",
        prioridad="alta",
        empleado="Luis Pérez",
    )

    encontrado = store.get_record(record["id"])
    assert encontrado is not None
    assert encontrado["prioridad"] == "alta"
    assert encontrado["empleado"] == "Luis Pérez"


def test_consultar_estado_es_case_insensitive(almacen_temporal):
    record = store.create_incidencia(
        titulo="VPN caída",
        descripcion="No conecta desde casa",
        prioridad="media",
        empleado="Marta Ruiz",
    )
    assert store.get_record(record["id"].lower()) is not None


def test_consultar_estado_inexistente_devuelve_none(almacen_temporal):
    assert store.get_record("SOL-2099-9999") is None


def test_crear_correo_y_listar_recientes(almacen_temporal):
    store.create_solicitud("teletrabajo", "Ana García", "Teletrabajo los martes")
    store.create_incidencia("Fallo VPN", "No conecta", "media", "Ana García")
    correo = store.create_correo(
        destinatario="jefa@auroratech.local",
        asunto="Solicitud de teletrabajo",
        cuerpo="Hola, me gustaría teletrabajar los martes.",
        empleado="Ana García",
    )

    assert correo["id"].startswith("MAIL-")
    assert correo["estado"] == "borrador"

    recientes = store.recent_records(limit=10)
    assert len(recientes) == 3
    assert {r["tipo"] for r in recientes} == {"solicitud", "incidencia", "correo"}


def test_los_ids_son_secuenciales(almacen_temporal):
    primero = store.create_incidencia("A", "a", "baja", "Ana")
    segundo = store.create_incidencia("B", "b", "baja", "Ana")
    assert primero["id"].endswith("0001")
    assert segundo["id"].endswith("0002")
