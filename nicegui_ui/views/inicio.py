"""Vista de Inicio: estado de conexión y resumen de cada módulo.

Las métricas y la lista de módulos siguen a `UI_OCULTAR` (secciones.py): una sección
oculta tampoco se anuncia aquí, o la portada mandaría a una página que da 404.

Refactor: Nicolás Cano Leal / Fecha: 2026-12-08
"""

from nicegui import ui

from nicegui_ui import secciones
from nicegui_ui.api_client import APIError, get_client
from nicegui_ui.layout import banda_tripulacion, banner_error, fila_metricas, metric_card, shell

# (ruta de la sección que lo muestra, etiqueta, recurso de la API). La ruta va primero
# para filtrar con `secciones.filtrar`, igual que el menú.
RECURSOS = [
    ("/calendario", "Clases", "clases"),
    ("/calendario", "Turnos personales", "turnos-personales"),
    ("/liveops", "Turnos equipo", "turnos-equipo"),
    ("/tareas", "Tareas", "tareas"),
    ("/notas", "Notas", "notas"),
]

MODULOS = [
    ("/calendario", "- 📅 **Calendario** — clases de estudio y turnos personales."),
    ("/liveops", "- 👥 **LiveOps Equipo** — turnos del equipo + importación CSV/Excel."),
    ("/tareas", "- ✅ **Registro de Tareas** — actividades por proyecto + dashboard."),
    ("/notas", "- 📝 **Notas** — notas Markdown/texto con exportación."),
    ("/tv", "- 📺 **TV Chile** — grilla de canales (solo lectura)."),
]


def modulos_md() -> str:
    """Lista de módulos del menú lateral, sin las secciones ocultas."""
    lineas = [linea for _, linea in secciones.filtrar(MODULOS)]
    return "**Módulos disponibles** (menú lateral):\n\n" + "\n".join(lineas)


def render() -> None:
    with shell("Inicio"):
        ui.label("Panel visual sobre la API REST (Django + DRF).").classes("text-sm text-gray-500")
        # Portada: la tripulación al completo. Va antes de los cortes por error de
        # conexión para que la página tenga identidad incluso si la API no responde.
        banda_tripulacion()
        api = get_client()

        # Una sola petición decide las tres cosas: si la API está viva, si acepta las
        # credenciales y —cuando no— por qué. Antes eran dos (`ping` + `autenticado`)
        # contra la misma URL, y el doble de gasto contra el rate limit.
        ok, status = api.estado_auth()
        if status is None:
            banner_error(
                f"No se pudo conectar con la API en {api.base}. Levanta el backend con "
                "`python manage.py runserver` o ajusta la variable de entorno API_BASE."
            )
            return
        if not ok:
            banner_error(_motivo(status, api.tiene_token))
            return

        with ui.row().classes("items-center no-wrap bg-green-900/30 rounded-lg p-3 w-full"):
            ui.icon("check_circle").classes("text-green-400 shrink-0")
            ui.label(f"Conectado a la API en {api.base}").classes("min-w-0 break-all")

        ui.label("Resumen").classes("text-lg font-medium")
        recursos = secciones.filtrar(RECURSOS)
        with fila_metricas(len(recursos)):
            for _, etiqueta, recurso in recursos:
                try:
                    # `contar` = 1 petición por recurso. Con `len(api.list(...))` la
                    # portada se descargaba las 543 tareas (11 páginas) para pintar un
                    # número, y unas pocas recargas agotaban el rate limit de la API.
                    metric_card(etiqueta, api.contar(recurso))
                except APIError as exc:
                    metric_card(etiqueta, "—", extra=f"error: {exc.status}")

        ui.separator()
        ui.markdown(modulos_md())


def _motivo(status: int | None, tiene_token: bool) -> str:
    """Mensaje del banner según lo que respondió la API.

    Un solo texto para todos los fallos mandaba a revisar el token aunque el problema
    fuese otro (el caso real: 429 por rate limit anunciado como credenciales inválidas).
    """
    if status in (401, 403) and not tiene_token:
        return (
            "La API responde pero exige autenticación y la UI no tiene token. Define "
            "API_TOKEN (variable de entorno o nicegui_ui/.env) y recarga. Crea el token "
            "con `python manage.py drf_create_token <usuario>` o desde el admin "
            "(Auth Token)."
        )
    if status in (401, 403):
        return (
            f"La API rechaza el token de la UI ({status}). Suele pasar cuando el token "
            "es de otra base de datos (p. ej. se creó en SQLite y la API ya corre sobre "
            "Postgres) o el usuario dueño del token se borró. Genera uno nuevo con "
            "`python manage.py drf_create_token <usuario>` y actualiza API_TOKEN en "
            "nicegui_ui/.env."
        )
    if status == 429:
        return (
            "Límite de peticiones alcanzado (429): la API aplica rate limiting (300/min "
            "por usuario). No es un problema de credenciales — espera un minuto y "
            "recarga, o sube THROTTLE_USER en el .env del backend."
        )
    return f"La API respondió {status} al comprobar las credenciales en {get_client().base}."
