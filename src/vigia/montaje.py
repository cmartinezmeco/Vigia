"""Monta la aplicación web: junta plantilla, estilos, lógica y datos en un único HTML autocontenido.

Cada vista tiene su fichero en web/js y web/css para poder trabajar en paralelo. El orden de las listas importa:
en CSS decide qué regla manda y en JS, qué constantes existen cuando se evalúa cada fichero. Un fichero nuevo solo
entra en la aplicación si se añade aquí (lo comprueba tests/test_montaje.py).
"""
from __future__ import annotations

import base64
import json
from collections import Counter
from pathlib import Path

WEB = Path(__file__).with_name("web")

# «arranque» va el último: pone en marcha la app cuando todo lo demás ya está definido
JS = ("nucleo", "datos", "componentes", "filtros", "mapa", "ahora", "hoy", "grupos", "historico", "red", "detalle", "tareas", "chat",
      "ajustes", "logo", "arranque")

# Capas, de menos a más prioridad: piezas comunes, estilo Cristal y vistas, móvil y extras, Retrofuturo y asistente
CSS = ("base", "mapa", "matriz", "detalle-base", "avisos", "chat-base",
       "cristal", "hoy", "ahora", "grupos", "historico", "filtros", "red", "tareas", "ajustes", "detalle",
       "movil", "extras", "arranque",
       "retro", "chat", "retro-cierre")

FUENTES = (("Funnel Display", "funnel-display.woff2"), ("Funnel Sans", "funnel-sans.woff2"),
           ("Barlow Condensed", "barlow-condensed.woff2"), ("Vigia Mono", "vigia-mono.woff2"))


def _b64(fichero: str) -> str:
    return base64.b64encode((WEB / fichero).read_bytes()).decode("ascii")


def _leer(fichero: str) -> str:
    return (WEB / fichero).read_text(encoding="utf-8")


RECURSOS = {
    **{fichero: "font/woff2" for _, fichero in FUENTES},
    "robot.png": "image/png",
    "robot-saludo.webp": "image/webp",
    "robot-batido.webp": "image/webp",
}


def estilos(incrustar: bool = True) -> str:
    """Hoja de estilos completa, con la tipografía y el robot incrustados."""
    # La tipografía va incrustada: la página no depende de internet (la sala del hackathon puede no tenerlo)
    def url(fichero: str) -> str:
        return f"data:{RECURSOS[fichero]};base64,{_b64(fichero)}" if incrustar else f"/assets/{fichero}"

    fuentes = "".join(
        f"@font-face{{font-family:'{familia}';font-style:normal;font-weight:300 800;font-display:swap;"
        f"src:url({url(fichero)}) format('woff2')}}"
        for familia, fichero in FUENTES)
    css = "".join(_leer(f"css/{parte}.css") for parte in CSS).replace("/*__FUENTE__*/", fuentes)
    css = css.replace("data:image/png;base64,__ROBOT_PNG__", url("robot.png"))
    for gesto in ("saludo", "batido"):
        css = css.replace(f"data:image/webp;base64,__ROBOT_{gesto.upper()}__", url(f"robot-{gesto}.webp"))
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


def html_servidor() -> str:
    """Sirve la estructura y arranca la aplicación cuando llega el primer JSON."""
    arranque = """fetch('/api/interfaz', { cache: 'no-store' }).then(async respuesta => {
      if (!respuesta.ok) throw Error('datos no disponibles');
      window.__VIGIA__ = await respuesta.json();
      document.getElementById('vista').textContent = '';
      const app = document.createElement('script');
      app.src = '/assets/app.js';
      app.onerror = mostrarError;
      document.body.appendChild(app);
    }).catch(mostrarError);
    function mostrarError() {
      document.getElementById('vista').textContent =
        'No se pudieron cargar los datos. Ejecuta vigia detectar y reinicia vigia servir.';
    }"""
    return (_leer("app.html")
            .replace("<style>/*__CSS__*/</style>", '<link rel="stylesheet" href="/assets/app.css">')
            .replace("<main class=\"escena\" id=\"vista\"></main>",
                     '<main class="escena" id="vista" aria-live="polite">Cargando Vigía…</main>')
            .replace("<script>window.__VIGIA__ = /*__DATOS__*/null;</script>", "")
            .replace("/*__JS__*/", arranque))


def datos_autonomos(datos: dict) -> dict:
    """El HTML de respaldo abre con las alertas del último día y su contexto observado."""
    dia = datos["hoy"]
    top = [a for a in datos["top"] if a["td"] == dia]
    todas = [a for a in datos["todas"] if a[4] == dia]
    abiertas = Counter(a[1] for a in todas)
    return {**datos, "top": top, "todas": todas,
            "rest": [{**r, "ab": abiertas[r["id"]]} for r in datos["rest"]],
            "mat": [{**r, "ab": abiertas[r["id"]]} for r in datos["mat"]],
            "win": {a["alerta_id"]: datos["win"][a["alerta_id"]] for a in top}}
