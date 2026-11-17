"""Compatibilidad: el panel estático es ahora la aplicación web (ver web.py)."""
from __future__ import annotations

from pathlib import Path

from .pipeline import Resultado
from .web import datos_app, generar_app


def datos_panel(res: Resultado) -> dict:
    return datos_app(res)


def generar_panel(res: Resultado, ruta: str | Path | None = None) -> Path:
    return generar_app(res, ruta)
