"""Graba los GIF del README (docs/media/*.gif) con la app real, a 1280 px de ancho.

    vigia ejecutar                      # genera outputs/vigia_app.html
    python scripts/gifs_readme.py       # necesita Playwright (pip install -e ".[e2e]") y ffmpeg en el PATH

Cada escena abre outputs/vigia_app.html en Chromium, la recorre como lo haría una persona y guarda los
fotogramas del screencast del navegador con su marca de tiempo. ffmpeg los une en un GIF con paleta propia.
El GIF «logo» es la animación del logo al abrir la app, pintada instante a instante con LOGO.pintar(svg, t).
Para que el GIF pese poco se apagan dos detalles del fondo que cambian todos los píxeles en cada fotograma:
el grano (casi invisible) y la deriva lenta de las luces. Todo lo demás es la app tal cual.
Con datos reales de RBE, las cifras salen tapadas (scripts/ocultar_cifras.py).
"""
from __future__ import annotations

import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ocultar_cifras import SCRIPT as OCULTAR, hace_falta
from playwright.async_api import Page, async_playwright

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "outputs" / "vigia_app.html"
SALIDA = RAIZ / "docs" / "media"
ANCHO, ALTO = 1280, 720
LIMITE_MB = 2.7


async def portada(pg: Page) -> None:
    await pg.goto(f"{APP.as_uri()}#inicio")
    await pg.wait_for_selector("#mapa-i .m-reg")
    await pg.mouse.move(200, 200)
    await pg.wait_for_timeout(1800)
    for x, y in ((420, 320), (640, 420), (880, 300)):          # el ratón se pasea antes de ir al mapa
        await pg.mouse.move(x, y, steps=12)
        await pg.wait_for_timeout(250)
    # una provincia con alertas del último día (su halo late, así que se apunta al centro del pulso)
    caja = await pg.locator("#mapa-i .m-pulso").first.bounding_box()
    cx, cy = caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2
    await pg.mouse.move(cx, cy, steps=14)
    await pg.wait_for_timeout(1300)
    await pg.mouse.click(cx, cy)
    await pg.wait_for_timeout(2200)
    await pg.locator("#mapa-i .m-volver").click()
    await pg.wait_for_timeout(1500)


async def briefing(pg: Page) -> None:
    await pg.goto(f"{APP.as_uri()}#inicio")
    await pg.wait_for_selector("#guia .carta-b.frente")
    await pg.evaluate("document.querySelector('#guia').scrollIntoView({block: 'center'})")
    await pg.mouse.move(640, 600)
    await pg.wait_for_timeout(1500)
    for _ in range(4):
        await pg.locator('#guia [data-mov="1"]').click()
        await pg.wait_for_timeout(1500)


async def detalle(pg: Page) -> None:
    await pg.goto(f"{APP.as_uri()}#alertas")
    await pg.wait_for_selector("#mos .tarj.abierta")
    await pg.wait_for_timeout(1300)
    tarj = pg.locator("#mos .tarj.abierta").first
    await tarj.hover()
    await pg.wait_for_timeout(500)
    await tarj.click()
    await pg.wait_for_selector("#lateral.on .p-scroll")
    await pg.wait_for_timeout(1600)
    caja = await pg.locator("#lateral .p-scroll").bounding_box()
    await pg.mouse.move(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)
    for _ in range(6):
        await pg.mouse.wheel(0, 320)
        await pg.wait_for_timeout(650)
    await pg.locator('#lateral [data-ir-sec="plan"]').click()           # «Qué hacer»: se pide un cambio al plan con texto libre
    await pg.wait_for_timeout(900)
    await pg.locator("#lateral [data-replan] input").click()
    await pg.keyboard.type("El gerente está de vacaciones esta semana", delay=35)
    await pg.wait_for_timeout(300)
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(1800)


async def red(pg: Page) -> None:
    await pg.goto(f"{APP.as_uri()}#red")
    await pg.wait_for_selector("#mapa-r .m-reg")
    await pg.wait_for_timeout(1200)
    pulsar = lambda sel: pg.locator(sel).evaluate("b => b.click()")     # sin desplazar la página
    await pulsar("#rb-play")
    await pg.wait_for_timeout(2500)
    await pulsar("#rb-vel")                                               # velocidad ×2
    await pg.wait_for_timeout(3500)
    await pulsar("#rb-play")
    await pulsar("#rb-ant")                                               # paso a paso
    await pg.wait_for_timeout(500)
    await pulsar("#rb-ant")
    await pg.wait_for_timeout(800)


async def grabar_logo(tmp: Path) -> list[tuple[Path, float]]:
    """La animación del logo al abrir la app, fotograma a fotograma: como el logo se pinta en función del tiempo
    (LOGO.pintar(svg, t) en js/logo.js), cada instante se pinta y se captura. Sale exacta y a ritmo constante."""
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 640, "height": 360}, device_scale_factor=2)
        await ctx.add_init_script("try{sessionStorage.setItem('vigia-arranque', '1')}catch(e){}")
        pg = await ctx.new_page()
        await pg.goto(f"{APP.as_uri()}#inicio")
        await pg.wait_for_selector("#vista > *")
        await pg.evaluate("""() => { const c = document.createElement('div'); c.className = 'arranque'; c.setAttribute('data-sin-traducir', '');
            c.innerHTML = '<div class="arr-marca"><span class="arr-logo"></span><b>Vigía</b></div><span class="arr-lema">Radar de ventas</span>';
            document.body.appendChild(c); document.body.classList.add('con-arranque');
            window.__logo = LOGO.nuevo(); c.querySelector('.arr-logo').appendChild(window.__logo); }""")
        await pg.evaluate("document.fonts.ready")
        caja = await pg.locator(".arranque .arr-marca").bounding_box()
        lema = await pg.locator(".arranque .arr-lema").bounding_box()
        x0, y0 = caja["x"] - 40, caja["y"] - 30
        clip = {"x": x0, "y": y0, "width": caja["width"] + 80, "height": lema["y"] + lema["height"] + 30 - y0}
        fotos, paso = [], 1 / 15
        for i in range(int(8.2 / paso)):
            t = min(i * paso, 7.2)                                        # al final se queda en el visor un segundo
            await pg.evaluate("t => LOGO.pintar(window.__logo, t)", t)
            ruta = tmp / f"logo_{i:05d}.png"
            await pg.screenshot(path=str(ruta), clip=clip)
            fotos.append((ruta, i * paso))
        await b.close()
    return fotos


ESCENAS = [("portada", portada, "claro"), ("briefing", briefing, "claro"), ("detalle", detalle, "claro"), ("red", red, "oscuro"),
           ("logo", None, "claro")]
OPCIONES = {"logo": {"ancho": 560}, "briefing": {"paleta": "full"}}   # full: que no se pierda el verde de la subida


async def grabar(nombre: str, escena, tema: str, tmp: Path) -> list[tuple[Path, float]]:
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": ANCHO, "height": ALTO}, device_scale_factor=1,
                                  color_scheme="dark" if tema == "oscuro" else "light")
        await ctx.add_init_script(f"try{{localStorage.setItem('vigia-cristal', JSON.stringify({{tema: '{tema}'}})); sessionStorage.setItem('vigia-arranque', '1')}}catch(e){{}}")
        await ctx.add_init_script("""addEventListener('DOMContentLoaded', () => document.head.insertAdjacentHTML('beforeend',
            '<style>.entorno .grano{display:none}.entorno .luz{animation:none}</style>'))""")
        if hace_falta(APP):
            await ctx.add_init_script(OCULTAR)
        pg = await ctx.new_page()
        cdp = await ctx.new_cdp_session(pg)
        fotos: list[tuple[Path, float]] = []
        grabando = {"on": False}

        async def fotograma(ev):
            if grabando["on"]:
                ruta = tmp / f"{nombre}_{len(fotos):05d}.png"
                ruta.write_bytes(base64.b64decode(ev["data"]))
                fotos.append((ruta, ev["metadata"]["timestamp"]))
            try:
                await cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
            except Exception:
                pass

        cdp.on("Page.screencastFrame", lambda ev: asyncio.ensure_future(fotograma(ev)))
        await cdp.send("Page.startScreencast", {"format": "png", "maxWidth": ANCHO, "maxHeight": ALTO, "everyNthFrame": 1})
        grabando["on"] = True
        await escena(pg)
        grabando["on"] = False
        await cdp.send("Page.stopScreencast")
        await b.close()
    return fotos


def sin_vacios(fotos: list[tuple[Path, float]]) -> list[tuple[Path, float]]:
    """Quita los fotogramas del principio en los que la página aún no se ha pintado (de un solo color)."""
    from PIL import Image
    for i, (ruta, _) in enumerate(fotos):
        bajo, alto = Image.open(ruta).convert("L").resize((64, 36)).getextrema()
        if alto - bajo > 30:
            return fotos[i:]
    return fotos


def a_gif(fotos: list[tuple[Path, float]], destino: Path, fps: int, colores: int, op: dict | None = None) -> float:
    op = op or {}
    lista = fotos[0][0].parent / f"{destino.stem}.txt"   # la lista va con los fotogramas, en la carpeta temporal
    filas = []
    for (ruta, t), (_, t2) in zip(fotos, fotos[1:] + [(None, fotos[-1][1] + 1.2)]):
        filas += [f"file '{ruta.as_posix()}'", f"duration {max(0.01, t2 - t):.3f}"]
    filas.append(f"file '{fotos[-1][0].as_posix()}'")
    lista.write_text("\n".join(filas), encoding="utf-8")
    filtro = (f"fps={fps},scale={op.get('ancho', ANCHO)}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors={colores}:stats_mode={op.get('paleta', 'diff')}[p];"
              f"[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-vf", filtro,
                    "-loop", "0", str(destino)], check=True)
    return destino.stat().st_size / 1024 / 1024


def main() -> None:
    if not APP.exists():
        raise SystemExit("Falta outputs/vigia_app.html: ejecuta antes `vigia ejecutar`.")
    if not shutil.which("ffmpeg"):
        raise SystemExit("Falta ffmpeg en el PATH.")
    SALIDA.mkdir(parents=True, exist_ok=True)
    pedidas = set(sys.argv[1:])
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for nombre, escena, tema in ESCENAS:
            if pedidas and nombre not in pedidas:
                continue
            fotos = sin_vacios(asyncio.run(grabar_logo(tmp) if escena is None else grabar(nombre, escena, tema, tmp)))
            destino = SALIDA / f"{nombre}.gif"
            # se baja la fluidez o la paleta hasta que el GIF quepa en el límite
            for fps, colores in ((15, 192), (12, 160), (10, 128), (8, 96)):
                mb = a_gif(fotos, destino, fps, colores, OPCIONES.get(nombre))
                if mb <= LIMITE_MB:
                    break
            print(f"docs/media/{nombre}.gif  {mb:.1f} MB  ({len(fotos)} fotogramas, {fps} fps, {colores} colores)")


if __name__ == "__main__":
    main()
