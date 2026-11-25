"""Monta la aplicación web: junta plantilla, estilos, lógica y datos en un único HTML autocontenido.

Cada vista tiene su fichero en web/js y web/css para poder trabajar en paralelo. El orden de las listas importa:
en CSS decide qué regla manda y en JS, qué constantes existen cuando se evalúa cada fichero. Un fichero nuevo solo
entra en la aplicación si se añade aquí (lo comprueba tests/test_montaje.py).
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

WEB = Path(__file__).with_name("web")

# «arranque» va el último: pone en marcha la app cuando todo lo demás ya está definido
JS = ("nucleo", "datos", "componentes", "filtros", "mapa", "hoy", "historico", "red", "detalle", "tareas", "chat",
      "ajustes", "logo", "arranque")

# Capas, de menos a más prioridad: piezas comunes, estilo Cristal y vistas, móvil y extras, Retrofuturo y asistente
CSS = ("base", "mapa", "matriz", "detalle-base", "avisos", "chat-base",
       "cristal", "hoy", "historico", "filtros", "red", "tareas", "ajustes", "detalle",
       "movil", "extras", "arranque",
       "retro", "chat", "retro-cierre")

FUENTES = (("Funnel Display", "funnel-display.woff2"), ("Funnel Sans", "funnel-sans.woff2"),
           ("Barlow Condensed", "barlow-condensed.woff2"), ("Vigia Mono", "vigia-mono.woff2"))


def _b64(fichero: str) -> str:
    return base64.b64encode((WEB / fichero).read_bytes()).decode("ascii")


def _leer(fichero: str) -> str:
    return (WEB / fichero).read_text(encoding="utf-8")


def estilos() -> str:
    """Hoja de estilos completa, con la tipografía y el robot incrustados."""
    # La tipografía va incrustada: la página no depende de internet (la sala del hackathon puede no tenerlo)
    fuentes = "".join(
        f"@font-face{{font-family:'{familia}';font-style:normal;font-weight:300 800;font-display:swap;"
        f"src:url(data:font/woff2;base64,{_b64(fichero)}) format('woff2')}}"
        for familia, fichero in FUENTES)
    css = "".join(_leer(f"css/{parte}.css") for parte in CSS).replace("/*__FUENTE__*/", fuentes)
    css = css.replace("__ROBOT_PNG__", _b64("robot.png"))
    for gesto in ("saludo", "batido"):
        css = css.replace(f"__ROBOT_{gesto.upper()}__", _b64(f"robot-{gesto}.webp"))
    return css


def logica() -> str:
    """JavaScript completo: idiomas y, después, cada parte en orden."""
    partes = ["i18n.js", *(f"js/{parte}.js" for parte in JS)]
    mapa = f"const PROV_MAPA = {_leer('provincias.json').strip()};"
    return "\n".join([mapa, *(_leer(p) for p in partes)]).replace("</script", "<\\/script")


def construir_html(datos: dict) -> str:
    """Ensambla plantilla + estilos + lógica + datos (los de web.datos_front) en un único documento."""
    carga = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (_leer("app.html").replace("/*__CSS__*/", estilos())
                             .replace("/*__JS__*/", logica())
                             .replace("/*__DATOS__*/null", carga))
