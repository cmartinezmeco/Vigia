"""Genera capturas fijas de la aplicación (docs/media/captura-*.jpg) a partir de outputs/vigia_app.html, con Playwright.

    python scripts/capturas.py            # tras `vigia ejecutar`

Sirven para el README, la presentación o para llevarlas a Figma. Los GIF animados los graba scripts/gifs_readme.py.
Con datos reales de RBE, las cifras salen tapadas (scripts/ocultar_cifras.py).
"""
from __future__ import annotations

from pathlib import Path

from ocultar_cifras import SCRIPT as OCULTAR, hace_falta
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "outputs" / "vigia_app.html"
SALIDA = RAIZ / "docs" / "media"
TOMAS = [  # nombre, vista, ancho, alto, tema, idioma
    ("hoy-claro", "inicio", 1440, 900, "claro", "es"),
    ("hoy-oscuro", "inicio", 1440, 900, "oscuro", "es"),
    ("alertas", "alertas", 1440, 900, "claro", "es"),
    ("tareas", "tareas", 1440, 900, "oscuro", "es"),
    ("hoy-movil", "inicio", 390, 844, "claro", "es"),
]


def main() -> None:
    if not APP.exists():
        raise SystemExit("Falta outputs/vigia_app.html: ejecuta antes `vigia ejecutar`.")
    SALIDA.mkdir(parents=True, exist_ok=True)
    tapar = hace_falta(APP)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for nombre, vista, ancho, alto, tema, idioma in TOMAS:
            ctx = b.new_context(viewport={"width": ancho, "height": alto}, device_scale_factor=2 if ancho < 500 else 1)
            ctx.add_init_script(f"try{{localStorage.setItem('vigia-cristal', JSON.stringify({{tema: '{tema}', idioma: '{idioma}'}})); sessionStorage.setItem('vigia-arranque', '1')}}catch(e){{}}")
            if tapar:
                ctx.add_init_script(OCULTAR)
            pg = ctx.new_page()
            pg.goto(f"{APP.as_uri()}#{vista}")
            pg.wait_for_selector("#vista > *")
            pg.mouse.move(ancho * .7, alto * .3)
            pg.wait_for_timeout(1800)
            pg.screenshot(path=str(SALIDA / f"captura-{nombre}.jpg"), type="jpeg", quality=84)
            ctx.close()
            print(f"docs/media/captura-{nombre}.jpg")
        b.close()


if __name__ == "__main__":
    main()
