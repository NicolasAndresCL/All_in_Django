"""
Tests de `UI_OCULTAR` (secciones.py): el parseo de la variable y su efecto en la UI real.

Los de página piden la fixture `ocultar` ANTES que `user`: el plugin de NiceGUI ejecuta
`main.py` al preparar `user`, y es ahí donde se registran (o no) las rutas, así que la
variable tiene que estar puesta antes.

Refactor: Nicolás Cano Leal / Fecha: 2026-12-08
"""

import pytest
import responses
from datos_api import mock_api
from nicegui.testing import User

from nicegui_ui import layout, secciones


def _rutas():
    """`main.RUTAS`, importado tarde: `main.py` hace `load_dotenv` al importarse, y hacerlo
    al recolectar los tests metía el API_TOKEN real de `nicegui_ui/.env` en el entorno
    antes que `test_cliente_api` (que espera el token de prueba)."""
    from nicegui_ui import main

    return main.RUTAS


# ─── parseo ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("valor", ["", "   ", ",", " , "])
def test_vacia_no_oculta_nada(valor):
    assert secciones.ocultas(valor) == frozenset()


def test_sin_variable_no_oculta_nada(monkeypatch):
    monkeypatch.delenv(secciones.VARIABLE, raising=False)
    assert secciones.ocultas() == frozenset()


def test_lee_la_variable_de_entorno(monkeypatch):
    monkeypatch.setenv(secciones.VARIABLE, "liveops,apagado")
    assert secciones.ocultas() == {"liveops", "apagado"}


def test_ignora_espacios_mayusculas_y_repetidos():
    assert secciones.ocultas(" LiveOps , apagado,liveops ") == {"liveops", "apagado"}


@pytest.mark.parametrize(
    "valor, malo",
    [
        ("liveop", "'liveop'"),  # error de tipeo: no puede pasar en silencio
        ("liveops,/apagado", "'/apagado'"),  # con barra: el nombre es sin ella
        ("inicio", "'inicio'"),  # la página de entrada no se oculta
    ],
)
def test_un_nombre_desconocido_es_un_error(valor, malo):
    with pytest.raises(ValueError, match=malo) as exc:
        secciones.ocultas(valor)
    assert "Válidas: calendario, liveops" in str(exc.value)


def test_cada_ocultable_es_una_ruta_real_de_la_ui():
    rutas = {ruta.strip("/") for ruta, _ in _rutas()}
    assert set(secciones.OCULTABLES) <= rutas
    assert "" in rutas and "" not in secciones.OCULTABLES  # Inicio existe y no se oculta


def test_menu_y_rutas_cubren_las_mismas_paginas():
    """Si alguien agrega una página solo al menú o solo a las rutas, el filtro dejaría
    un botón que lleva a un 404 (o una ruta sin botón)."""
    assert [r for r, _, _ in layout.PAGINAS] == [r for r, _ in _rutas()]


def test_filtrar_conserva_el_orden_y_la_forma():
    ocultar = secciones.ocultas("liveops,apagado")
    quedan = secciones.filtrar(layout.PAGINAS, ocultar)
    assert [r for r, _, _ in quedan] == ["/", "/calendario", "/tareas", "/notas", "/tv"]
    assert quedan[0] == layout.PAGINAS[0]


# ─── efecto en la UI ─────────────────────────────────────────────────────────
@pytest.fixture
def ocultar(monkeypatch):
    monkeypatch.setenv(secciones.VARIABLE, "liveops,apagado")


async def test_las_secciones_ocultas_no_salen_en_el_menu_ni_en_inicio(ocultar, user: User) -> None:
    """Menú lateral, lista de módulos y métricas de la portada: ninguno anuncia una
    sección oculta (mandarían a un 404)."""
    with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        mock_api(rsps)
        await user.open("/")
        await user.should_see("Calendario")
        await user.should_see("Registro de Tareas")
        await user.should_see("Turnos personales")
        await user.should_not_see("LiveOps Equipo")
        await user.should_not_see("Turnos equipo")
        await user.should_not_see("Apagado")


async def test_la_ruta_de_una_seccion_oculta_da_404(ocultar, user: User) -> None:
    for ruta in ("/liveops", "/apagado"):
        respuesta = await user.http_client.get(ruta)
        assert respuesta.status_code == 404, ruta
    with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        mock_api(rsps)
        respuesta = await user.http_client.get("/calendario")
    assert respuesta.status_code == 200


@pytest.fixture
def sin_ocultar(monkeypatch):
    monkeypatch.delenv(secciones.VARIABLE, raising=False)


async def test_sin_variable_el_menu_tiene_todas_las_secciones(sin_ocultar, user: User) -> None:
    with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        mock_api(rsps)
        await user.open("/")
        await user.should_see("LiveOps Equipo")
        await user.should_see("Turnos equipo")
        await user.should_see("Apagado")
