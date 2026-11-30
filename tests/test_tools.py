import pytest

from agent import config, tools


@pytest.fixture
def almacen_temporal(tmp_path, monkeypatch):
    registry = tmp_path / "registro"
    drafts = tmp_path / "salidas" / "borradores"
    monkeypatch.setattr(config, "REGISTRY_DIR", registry)
    monkeypatch.setattr(config, "DRAFTS_DIR", drafts)
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    return tmp_path


def test_buscar_documentos_devuelve_citas():
    salida = tools.buscar_documentos.invoke(
        {"consulta": "antelación para pedir vacaciones", "max_resultados": 2}
    )
    assert "Vacaciones" in salida
    assert "›" in salida


def test_listar_documentos_incluye_secciones():
    salida = tools.listar_documentos.invoke({})
    assert "Manual del empleado" in salida or "Manual" in salida
    assert "Seguridad" in salida


def test_preparar_solicitud_registra_y_devuelve_id(almacen_temporal):
    salida = tools.preparar_solicitud.invoke(
        {
            "tipo": "vacaciones",
            "empleado": "Ana García",
            "resumen": "Vacaciones del 20 al 31 de julio",
            "detalles": "10 días laborables",
        }
    )
    assert "SOL-" in salida
    registro = almacen_temporal / "registro" / "solicitudes.jsonl"
    assert registro.exists()


def test_registrar_incidencia_y_consultar_estado(almacen_temporal):
    salida = tools.registrar_incidencia_ti.invoke(
        {
            "titulo": "Portátil no arranca",
            "descripcion": "Pantalla negra",
            "prioridad": "alta",
            "empleado": "Luis Pérez",
        }
    )
    assert "INC-" in salida
    referencia = salida.split("identificador ")[1].split(" ")[0]
    estado = tools.consultar_estado.invoke({"referencia": referencia})
    assert "abierta" in estado
    assert "alta" in estado


def test_guardar_borrador_correo_no_envia(almacen_temporal):
    salida = tools.guardar_borrador_correo.invoke(
        {
            "destinatario": "responsable@auroratech.local",
            "asunto": "Teletrabajo",
            "cuerpo": "Hola, me gustaría teletrabajar los martes.",
            "empleado": "Ana García",
        }
    )
    assert "MAIL-" in salida
    assert "No se ha enviado" in salida


def test_consultar_estado_inexistente(almacen_temporal):
    salida = tools.consultar_estado.invoke({"referencia": "INC-2099-0001"})
    assert "No existe" in salida
