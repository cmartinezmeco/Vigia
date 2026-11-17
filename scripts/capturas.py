"""Genera capturas de la aplicación (docs/capturas/) a partir de outputs/vigia_app.html, con Playwright.

    python scripts/capturas.py            # tras `vigia ejecutar`

Sirven para el README, la presentación o para llevarlas a Figma.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "outputs" / "vigia_app.html"
SALIDA = RAIZ / "docs" / "capturas"
TOMAS = [  # nombre, vista, ancho, alto, tema, acciones previas
    ("01-hoy", "hoy", 1440, 900, "light", []),
    ("02-alerta", "alertas", 1440, 1500, "light", []),
    ("03-prioridad-ajustable", "alertas", 1440, 900, "light", ["#btn-pesos"]),
    ("04-red-semanas", "red", 1440, 900, "light", []),
    ("05-red-mapa", "red", 1440, 900, "dark", [".seg[data-seg=modo] button[data-v=mapa]"]),
    ("06-informe", "informe", 1440, 1100, "light", []),
    ("07-metodo", "metodo", 1440, 1000, "light", []),
    ("08-hoy-oscuro", "hoy", 1440, 900, "dark", []),
    ("09-copilot", "alertas", 1440, 900, "light", ["#btn-copilot"]),
    ("10-hoy-movil", "hoy", 390, 844, "light", []),
    ("11-alerta-movil", "alertas", 390, 844, "dark", []),
]


def main() -> None:
    if not APP.exists():
        raise SystemExit("Falta outputs/vigia_app.html: ejecuta antes `vigia ejecutar`.")
    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta = next((r for r in (shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")) if r), None)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=ruta, args=["--no-sandbox"]) if ruta else p.chromium.launch()
        for nombre, vista, ancho, alto, tema, acciones in TOMAS:
            pg = b.new_page(viewport={"width": ancho, "height": alto}, color_scheme=tema, device_scale_factor=2 if ancho < 500 else 1)
            pg.goto(f"{APP.as_uri()}#{vista}")
            pg.wait_for_selector("#vista > *")
            for sel in acciones:
                pg.locator(sel).click()
            if nombre == "09-copilot":
                pg.locator("#copilot-entrada").fill("¿Qué tengo que mirar primero esta semana?")
                pg.keyboard.press("Enter")
                pg.wait_for_selector(".msg.bot .origen")
            pg.wait_for_timeout(900)
            pg.screenshot(path=str(SALIDA / f"{nombre}.jpg"), type="jpeg", quality=84)
            pg.close()
            print(f"docs/capturas/{nombre}.jpg")
        b.close()


if __name__ == "__main__":
    main()
