"""Graba los GIF del README (docs/media/*.gif) con la app real, a 1280 px de ancho.

    vigia ejecutar                      # genera outputs/vigia_app.html
    python scripts/gifs_readme.py       # necesita Playwright (pip install -e ".[e2e]") y ffmpeg en el PATH

Cada escena abre outputs/vigia_app.html en Chromium, la recorre como lo haría una persona y guarda los
fotogramas del screencast del navegador con su marca de tiempo. ffmpeg los une en un GIF con paleta propia.
Para que el GIF pese poco se apagan dos detalles del fondo que cambian todos los píxeles en cada fotograma:
el grano (casi invisible) y la deriva lenta de las luces. Todo lo demás es la app tal cual.
"""
from __future__ import annotations

import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.async_api import Page, async_playwright

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "outputs" / "vigia_app.html"
SALIDA = RAIZ / "docs" / "media"
ANCHO, ALTO = 1280, 720
LIMITE_MB = 2.9


async def portada(pg: Page) -> None:
    await pg.goto(f"{APP.as_uri()}#inicio")
    await pg.wait_for_selector("#mapa-i .m-reg")
    await pg.mouse.move(200, 200)
    await pg.wait_for_timeout(1800)
    for x, y in ((420, 320), (640, 420), (880, 300)):          # el paisaje se mueve con el ratón
        await pg.mouse.move(x, y, steps=12)
        await pg.wait_for_timeout(250)
    # una región con alertas abiertas (su halo late, así que se apunta al centro de la burbuja)
    caja = await pg.locator("#mapa-i .m-reg:has(.m-pulso) .m-burb").first.bounding_box()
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
    indice = pg.locator("#lateral .p-indice a")
    if await indice.count() > 1:
        await indice.nth(1).click()
        await pg.wait_for_timeout(1300)


async def red(pg: Page) -> None:
    await pg.goto(f"{APP.as_uri()}#red")
    await pg.wait_for_selector("#mapa-r .m-reg")
    await pg.wait_for_timeout(1200)
    await pg.locator("#rb-play").click()
    await pg.wait_for_timeout(7000)
    await pg.locator("#rb-play").click()
    await pg.wait_for_timeout(600)


ESCENAS = [("portada", portada, "claro"), ("briefing", briefing, "claro"), ("detalle", detalle, "claro"), ("red", red, "oscuro")]


async def grabar(nombre: str, escena, tema: str, tmp: Path) -> list[tuple[Path, float]]:
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": ANCHO, "height": ALTO}, device_scale_factor=1,
                                  color_scheme="dark" if tema == "oscuro" else "light")
        await ctx.add_init_script(f"try{{localStorage.setItem('vigia-cristal', JSON.stringify({{tema: '{tema}'}})); sessionStorage.setItem('vigia-arranque', '1')}}catch(e){{}}")
        await ctx.add_init_script("""addEventListener('DOMContentLoaded', () => document.head.insertAdjacentHTML('beforeend',
            '<style>.entorno .grano{display:none}.entorno .luz{animation:none}</style>'))""")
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


def a_gif(fotos: list[tuple[Path, float]], destino: Path, fps: int, colores: int) -> float:
    lista = fotos[0][0].parent / f"{destino.stem}.txt"   # la lista va con los fotogramas, en la carpeta temporal
    filas = []
    for (ruta, t), (_, t2) in zip(fotos, fotos[1:] + [(None, fotos[-1][1] + 1.2)]):
        filas += [f"file '{ruta.as_posix()}'", f"duration {max(0.01, t2 - t):.3f}"]
    filas.append(f"file '{fotos[-1][0].as_posix()}'")
    lista.write_text("\n".join(filas), encoding="utf-8")
    filtro = (f"fps={fps},scale={ANCHO}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors={colores}:stats_mode=diff[p];"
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
            fotos = asyncio.run(grabar(nombre, escena, tema, tmp))
            destino = SALIDA / f"{nombre}.gif"
            # se baja la fluidez o la paleta hasta que el GIF quepa en el límite
            for fps, colores in ((15, 192), (12, 160), (10, 128), (8, 96)):
                mb = a_gif(fotos, destino, fps, colores)
                if mb <= LIMITE_MB:
                    break
            print(f"docs/media/{nombre}.gif  {mb:.1f} MB  ({len(fotos)} fotogramas, {fps} fps, {colores} colores)")


if __name__ == "__main__":
    main()
