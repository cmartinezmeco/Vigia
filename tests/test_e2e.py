"""Revisión de la aplicación en un navegador real con Playwright.

Recorre todas las vistas en escritorio y móvil, en claro y oscuro, y comprueba lo que un test de datos no ve:
errores de consola, desbordes horizontales, que cada interacción hace lo que dice y que el movimiento solo
aparece al cambiar de sección. Las capturas para el README, el pitch o Figma las genera scripts/capturas.py.

    pip install playwright && playwright install chromium     # o usa el Chrome del sistema
    pytest tests/test_e2e.py -q

Si Playwright o el navegador no están instalados, el test se omite.
"""
from __future__ import annotations

import shutil
import pytest

playwright = pytest.importorskip("playwright.sync_api")
from vigia import web  # noqa: E402

VISTAS = ["hoy", "alertas", "red", "informe", "metodo"]


@pytest.fixture(scope="module")
def navegador():
    with playwright.sync_playwright() as p:
        ruta = next((r for r in (shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")) if r), None)
        try:
            b = p.chromium.launch(executable_path=ruta, args=["--no-sandbox"]) if ruta else p.chromium.launch()
        except Exception as e:  # sin navegador disponible
            pytest.skip(f"No hay navegador para Playwright: {e}")
        yield b
        b.close()


@pytest.fixture(scope="module")
def url(resultado, tmp_path_factory):
    return web.generar_app(resultado, tmp_path_factory.mktemp("app") / "vigia_app.html").as_uri()


def _pagina(navegador, url, ancho, alto, tema="light", vista="hoy"):
    pg = navegador.new_page(viewport={"width": ancho, "height": alto}, color_scheme=tema)
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.goto(f"{url}#{vista}")
    pg.wait_for_selector("#vista > *")
    return pg, errores


@pytest.mark.parametrize("ancho,alto,tema", [(1440, 900, "light"), (1440, 900, "dark"), (1024, 768, "light"), (390, 844, "light"), (390, 844, "dark")])
def test_todas_las_vistas_sin_errores_ni_desbordes(navegador, url, ancho, alto, tema):
    pg, errores = _pagina(navegador, url, ancho, alto, tema)
    for v in VISTAS:
        pg.evaluate("h => { location.hash = h }", v)
        pg.wait_for_timeout(450)
        assert pg.locator("#vista > *").count() >= 1, v
        ancho_doc = pg.evaluate("document.documentElement.scrollWidth")
        assert ancho_doc <= ancho + 1, f"desborde horizontal en {v} a {ancho}px: {ancho_doc}"
        desborde = pg.evaluate("(() => { const v = document.querySelector('#vista'); return v.scrollWidth - v.clientWidth; })()")
        assert desborde <= 1, f"la vista {v} se desborda {desborde}px a {ancho}px"
    assert errores == []
    pg.close()


def test_recorrido_completo(navegador, url):
    pg, errores = _pagina(navegador, url, 1440, 900)
    # Hoy: el mapa pinta un punto por restaurante y la primera prioridad lleva a su alerta
    n_rest = pg.evaluate("window.__VIGIA__.restaurantes.filter(r => r.lat != null).length")
    assert pg.locator("#mapa-hero circle.r").count() == n_rest
    pg.locator(".pr-fila").first.click()
    pg.wait_for_selector("#detalle h2")
    assert pg.evaluate("location.hash").startswith("#a-")
    assert pg.locator("#vista.llega").count() == 1                      # al cambiar de sección, la vista entra

    # Alertas: elegir otra, cambiar el rango del gráfico, filtrar
    titulo = pg.locator("#detalle h2").inner_text()
    pg.locator(".fila").nth(1).click()
    assert pg.locator("#detalle h2").inner_text() != titulo
    pg.locator(".seg[data-seg=rango] button[data-v='180']").click()
    assert pg.locator("#graf svg path.real").count() == 1
    pg.locator("[data-conmuta=abiertas]").click()
    abiertas = pg.evaluate("window.__VIGIA__.alertas.filter(a => !a.agrupada_en && a.estado === 'abierta').length")
    assert pg.locator(".fila").count() == abiertas
    assert pg.locator("#vista.llega").count() == 0                      # filtrar no vuelve a animar la vista
    pg.locator("[data-conmuta=abiertas]").click()

    # Prioridad ajustable: con todo el peso en la duración, la primera alerta es de las que más duran
    pg.locator("#btn-pesos").click()
    for k, val in (("i", "0"), ("s", "0"), ("p", "100")):
        pg.locator(f"#peso-{k}").fill(val)
    assert pg.locator("#out-p").inner_text().startswith("100")
    primera = pg.locator(".fila").first.get_attribute("data-al")
    assert pg.evaluate("id => window.__VIGIA__.alertas.find(a => a.alerta_id === id).persistencia", primera) == 1
    pg.locator("#pesos-reset").click()
    assert pg.locator(".fila").first.get_attribute("data-al") == pg.evaluate(
        "window.__VIGIA__.alertas.filter(a => !a.agrupada_en).sort((a, b) => b.score0 - a.score0)[0].alerta_id")

    # Valoración: se marca y se refleja en la lista
    pg.locator("[data-val=util]").click()
    assert pg.locator("[data-val=util]").get_attribute("aria-pressed") == "true"
    assert pg.locator(".fila[aria-current=true] .val").inner_text() == "Útil"

    # Copilot: responde con la tabla de alertas y cita alertas pulsables
    pg.locator("#btn-copilot").click()
    pg.locator("#copilot-entrada").fill("¿Qué tengo que mirar primero esta semana?")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".msg.bot .origen", timeout=5000)
    assert "alertas" in pg.locator(".msg.bot").last.inner_text()
    assert pg.locator(".msg.bot button.aid").count() >= 1
    pg.keyboard.press("Escape")
    assert pg.locator("#copilot").is_hidden()

    # Buscador con teclado
    pg.keyboard.press("Control+k")
    pg.locator("#paleta-entrada").fill(pg.evaluate("window.__VIGIA__.restaurantes[0].nombre"))
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".r-cab h2")
    assert pg.evaluate("location.hash").startswith("#r-")

    # Red: mapa y salto a la ficha
    pg.evaluate("location.hash = 'red'")
    pg.wait_for_selector(".seg[data-seg=modo]")
    pg.locator(".seg[data-seg=modo] button[data-v=mapa]").click()
    pg.locator("#mapa-red circle.r").last.click()
    pg.wait_for_selector(".r-cab h2")
    assert pg.evaluate("location.hash").startswith("#r-")

    # Informe y tema
    pg.evaluate("location.hash = 'informe'")
    pg.wait_for_selector(".informe")
    assert 1 <= pg.locator(".informe .item").count() <= 5
    pg.locator("#btn-tema").click()
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    assert errores == []
    pg.close()


def test_teclado_recorre_las_alertas(navegador, url):
    pg, errores = _pagina(navegador, url, 1440, 900, vista="alertas")
    primera = pg.locator(".fila[aria-current=true]").get_attribute("data-al")
    pg.keyboard.press("j")
    segunda = pg.locator(".fila[aria-current=true]").get_attribute("data-al")
    assert segunda != primera
    assert pg.locator("#graf.trazar").count() == 0                      # con el teclado no hay animación de trazo
    pg.keyboard.press("k")
    assert pg.locator(".fila[aria-current=true]").get_attribute("data-al") == primera
    assert errores == []
    pg.close()
