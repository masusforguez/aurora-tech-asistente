import pytest

from agent import rag


def test_search_vacaciones_devuelve_el_documento_correcto():
    hits = rag.search("cuántos días de vacaciones y antelación", k=3)
    assert hits
    assert any("Vacaciones" in hit.chunk.doc for hit in hits[:2])


def test_search_vpn_devuelve_documento_de_it():
    hits = rag.search("VPN contraseña portátil", k=3)
    assert hits
    assert any("Soporte IT" in hit.chunk.doc for hit in hits[:2])


def test_search_gastos_devuelve_documento_de_viajes():
    hits = rag.search("dieta hotel reembolso viaje", k=3)
    assert hits
    assert any("Gastos de viaje" in hit.chunk.doc for hit in hits[:2])


def test_listar_documentos_incluye_los_ocho_ficheros():
    docs = rag.list_documents()
    assert len(docs) == 8
    assert all(sections for sections in docs.values())


def test_busqueda_sin_resultados_es_vacia():
    assert rag.search("xyzzy plugh", k=3) == []


@pytest.mark.parametrize("consulta", ["", "   ", "de la el los"])
def test_busqueda_vacia_no_falla(consulta):
    assert rag.search(consulta, k=3) == []
