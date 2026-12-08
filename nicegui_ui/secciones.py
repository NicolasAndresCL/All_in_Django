"""
secciones.py — Qué secciones de la UI se ocultan en este despliegue (`UI_OCULTAR`).

Hay secciones que solo tienen sentido en una máquina: «Apagado» programa `shutdown.exe`
del Windows local (en un contenedor apagaría el contenedor) y «LiveOps Equipo» queda
vacía en el VPS, donde los turnos del equipo no se suben por ser datos de terceros. En vez
de borrarlas del código (y perderlas también en el Lenovo), cada despliegue decide cuáles
ocultar con una variable de entorno:

    UI_OCULTAR=liveops,apagado

Una sección oculta desaparece del menú y su ruta no se registra (la URL escrita a mano da
404). La API no cambia. Inicio («/») no se puede ocultar: es la página de entrada.

Un nombre desconocido es un ERROR al arrancar, no se ignora: un `UI_OCULTAR=liveop` mal
escrito dejaría la sección a la vista sin que nada lo dijera.

Refactor: Nicolás Cano Leal / Fecha: 2026-12-08
"""

import os
from collections.abc import Iterable

VARIABLE = "UI_OCULTAR"

# Nombre en UI_OCULTAR = la ruta sin la barra inicial. Inicio no está: no se oculta.
OCULTABLES = ("calendario", "liveops", "tareas", "notas", "tv", "apagado")


def ocultas(valor: str | None = None) -> frozenset[str]:
    """Secciones a ocultar según `UI_OCULTAR` (o `valor`, para probar sin tocar el entorno).

    Acepta una lista separada por comas, sin distinguir mayúsculas y con espacios
    alrededor. Vacía o ausente = no se oculta nada.

    Raises:
        ValueError: si algún nombre no es una sección ocultable.
    """
    if valor is None:
        valor = os.environ.get(VARIABLE, "")
    nombres = {n.strip().lower() for n in valor.split(",") if n.strip()}
    desconocidos = sorted(nombres - set(OCULTABLES))
    if desconocidos:
        raise ValueError(
            f"{VARIABLE}: sección desconocida {', '.join(repr(d) for d in desconocidos)}. "
            f"Válidas: {', '.join(OCULTABLES)}."
        )
    return frozenset(nombres)


def visible(ruta: str, ocultar: frozenset[str] | None = None) -> bool:
    """True si la ruta (`/liveops`) no está entre las ocultas."""
    if ocultar is None:
        ocultar = ocultas()
    return ruta.strip("/") not in ocultar


def filtrar[T: tuple](entradas: Iterable[T], ocultar: frozenset[str] | None = None) -> list[T]:
    """Deja solo las entradas visibles de una lista cuyo primer elemento es la ruta.

    Sirve igual para `layout.PAGINAS` (ruta, icono, nombre) que para `main.RUTAS`
    (ruta, render): menú y rutas se filtran con la MISMA regla y no se desalinean.
    """
    if ocultar is None:
        ocultar = ocultas()
    return [e for e in entradas if visible(e[0], ocultar)]
