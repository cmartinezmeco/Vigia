"""Revisión de la aplicación (estilo Cristal) en un navegador real con Playwright.

Recorre todas las vistas (Hoy, Alertas, La red, Tareas y Ajustes) y el detalle de una alerta a 1440, 1024 y 390 px,
en claro y oscuro, y comprueba lo que un test de datos no ve: errores de consola, desbordes horizontales y que
cada interacción hace lo que dice (mapa, briefing, filtros, búsqueda, detalle, plan, tareas, tema y asistente).
También comprueba que, servida con `vigia servir` y con IA, el asistente y la explicación usan el servidor y las
valoraciones se guardan en outputs/feedback.csv.

    pip install -e ".[e2e]" && playwright install chromium
    pytest tests/test_e2e.py -q

Si Playwright o el navegador no están instalados, el test se omite.
"""
from __future__ import annotations

import json
import shutil
import threading
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
from vigia import montaje, web  # noqa: E402

VISTAS = ["inicio", "alertas", "red", "tareas", "ajustes"]
TAMANOS = [(1440, 900), (1024, 768), (390, 844)]
TEMAS = ["claro", "oscuro"]

# Elementos que no pueden salirse de la pantalla por la derecha (los SVG del mapa se recortan dentro de su ventana)
SIN_SALIRSE = ".ventana, .tarj, .carta-b, .cab-vista, .saludo-e, .riel, .bot, .lateral.on, .p-sec, .tk"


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


def _pagina(navegador, url, ancho=1440, alto=900, tema="claro", vista="inicio"):
    ctx = navegador.new_context(viewport={"width": ancho, "height": alto})
    ctx.add_init_script(f"try{{localStorage.setItem('vigia-cristal', JSON.stringify({{tema: '{tema}'}})); sessionStorage.setItem('vigia-arranque', '1')}}catch(e){{}}")
    pg = ctx.new_page()
    errores: list[str] = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.goto(f"{url}#{vista}")
    pg.wait_for_selector("#vista > *")
    return pg, errores


def _ir(pg, vista):
    pg.evaluate("h => { location.hash = h }", vista)
    pg.wait_for_function("h => document.querySelector('#riel [data-v=\"' + h + '\"]')?.classList.contains('on')", arg=vista)
    pg.wait_for_timeout(350)


def _desbordes(pg, ancho):
    return pg.evaluate("""([sel, W]) => [...document.querySelectorAll(sel)]
        .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.right > W + 1 || r.left < -1); })
        .map(e => e.className + ' → ' + Math.round(e.getBoundingClientRect().right))""", [SIN_SALIRSE, ancho])


@pytest.mark.parametrize("estado_api", [200, 503])
def test_mapa_hoy_sin_historico_conserva_la_red_cargada(navegador, resultado, estado_api):
    """Los ejemplos del contrato no pueden sustituir una interfaz con datos reales."""
    datos = web.datos_front(resultado)
    datos["sinteticos"] = False
    datos["red"] = {"puntos": [], "locales": [
        {"restaurante_id": r["id"], "desviacion_pct": -8, "alertas": 1} for r in datos["rest"]]}
    html = montaje.construir_html(datos)
    ctx = navegador.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script("sessionStorage.setItem('vigia-arranque', '1')")
    pg = ctx.new_page()
    peticiones_dia = []

    def responder(route):
        ruta = route.request.url.split("localhost:8123")[-1]
        if ruta.startswith(("/api/dia", "/api/red")):
            peticiones_dia.append(ruta)
            return route.fulfill(status=500, body="No debe consultar otra red")
        if ruta == "/api/interfaz/estado":
            return route.fulfill(json={"servidor": True, "ia": False})
        if ruta == "/api/estado":
            return route.fulfill(status=estado_api, json={"sinteticos": True,
                "primera_fecha": "2026-08-02", "ultima_fecha": "2026-09-30"})
        route.fulfill(content_type="text/html", body=html)

    pg.route("http://localhost:8123/**", responder)
    try:
        pg.goto("http://localhost:8123/")
        pg.wait_for_function("DIA.datos && LOC.size > 0")
        assert pg.evaluate("DIA.api") is False
        assert pg.evaluate("DIA.fecha === D.hasta") is True
        assert pg.evaluate("D.rest.every(r => LOC.has(r.id))") is True
        assert peticiones_dia == []
        assert "vigia detectar" in pg.locator("[data-hoy-orig]").text_content()
        assert pg.locator("#mapa-i .m-disco").count() > 0
        # Incluso sin datos comparables, los contornos y el acceso a los locales se conservan.
        pg.evaluate("LOC = new Map(); MAPA.pintar(false)")
        assert pg.evaluate("[...document.querySelectorAll('#mapa-i .m-burb')].every(e => !['none', 'rgba(0, 0, 0, 0)'].includes(getComputedStyle(e).fill))")
        pg.locator("#mapa-i .m-reg").first.dispatch_event("click")
        pg.wait_for_selector("#mapa-i .m-loc")
    finally:
        ctx.close()


@pytest.mark.parametrize("tema", TEMAS)
@pytest.mark.parametrize("ancho,alto", TAMANOS)
def test_vistas_sin_errores_ni_desbordes(navegador, url, ancho, alto, tema):
    pg, errores = _pagina(navegador, url, ancho, alto, tema)
    assert pg.evaluate("document.documentElement.dataset.tema") == tema
    for v in VISTAS:
        _ir(pg, v)
        assert pg.locator("#vista > *").count() >= 1, v
        assert pg.evaluate("document.documentElement.scrollWidth") <= ancho, f"desborde horizontal en {v} a {ancho}px"
        assert pg.evaluate("(() => { const v = document.querySelector('#vista'); return v.scrollWidth - v.clientWidth; })()") <= 1, v
        assert _desbordes(pg, ancho) == [], f"{v} a {ancho}px"
    # el detalle de una alerta también cabe, con su índice o sin él según el ancho
    _ir(pg, "alertas")
    pg.locator("#mos .tarj").first.click()
    pg.wait_for_selector("#lateral.on .p-scroll")
    pg.wait_for_timeout(700)
    assert _desbordes(pg, ancho) == [], f"detalle a {ancho}px"
    assert pg.evaluate("(() => { const s = document.querySelector('#lateral .p-scroll'); return s.scrollWidth - s.clientWidth; })()") <= 1
    assert pg.locator("#lateral .p-lado").is_visible() == (ancho > 1000)
    pg.keyboard.press("Escape")
    assert pg.locator("#lateral.on").count() == 0
    # en móvil el riel es una barra de pestañas abajo
    if ancho < 760:
        caja = pg.locator("#riel").bounding_box()
        assert caja["y"] > alto / 2 and caja["width"] > ancho * .8
    assert errores == []
    pg.context.close()


def test_recorrido_completo(navegador, url):
    pg, errores = _pagina(navegador, url)

    # Hoy: el mapa pinta cada provincia con datos y al pulsar una salen sus locales en una lista
    n_reg = pg.evaluate("EN_MAPA.length")
    assert pg.locator("#mapa-i .m-reg").count() == n_reg
    pg.locator("#mapa-i .m-reg").first.dispatch_event("click")
    pg.wait_for_selector("#mapa-i .m-loc")
    assert pg.locator("#mapa-i .m-volver").is_visible()
    pg.locator("#mapa-i .m-volver").click()
    pg.wait_for_selector("#mapa-i .m-reg")

    # Briefing: una carta por alerta abierta y otra de resumen; pasar carta cambia la de delante
    n_abiertas = pg.evaluate("ABIERTAS.length")
    assert pg.locator("#guia .carta-b").count() == n_abiertas + 1
    if n_abiertas:
        primera = pg.locator("#guia .carta-b.frente").get_attribute("data-k")
        pg.locator('#guia [data-mov="1"]').click()
        pg.wait_for_timeout(900)
        assert pg.locator("#guia .carta-b.frente").get_attribute("data-k") != primera

    # Alertas: los filtros y la búsqueda en lenguaje natural (desde el asistente) reducen la lista y se pueden quitar
    _ir(pg, "alertas")
    total = pg.locator("#mos .tarj").count()
    assert total == pg.evaluate("listaAlertas().length")
    pg.locator("#b-filt2").click()
    assert pg.locator("#panel-f.on").count() == 1
    pg.locator('#filtros [data-fk="dir"][data-fv="-1"]').click()
    pg.wait_for_timeout(300)
    caidas = pg.evaluate("TOP.filter(a => a.direccion !== 'subida').length")
    assert pg.locator("#mos .tarj").count() == caidas
    assert pg.locator("#activos .f-activo").count() == 1
    pg.keyboard.press("Escape")
    pg.locator('#activos [data-quita="*"]').click()
    assert pg.locator("#mos .tarj").count() == total
    pg.locator("#b-buscar").click()                                      # «Buscar» abre el asistente
    pg.locator("#bot-in").fill("autoking abiertas")
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.querySelectorAll('#activos .f-activo').length === 2")
    esperadas = pg.evaluate("TOP.filter(a => a.estado === 'abierta' && a.canal === 'Autoking').length")
    assert pg.locator("#mos .tarj").count() == esperadas or (esperadas == 0 and pg.locator("#mos .vacio").count() == 1)
    pg.keyboard.press("Escape")
    pg.locator('#activos [data-quita="*"]').click()

    # Detalle: abre la alerta pulsada, el índice lleva a cada apartado y la valoración se marca
    tarj = pg.locator("#mos .tarj").first
    aid = tarj.get_attribute("data-id")
    tarj.click()
    pg.wait_for_selector("#lateral.on .p-tit")
    titulo = pg.locator("#lateral .p-tit").inner_text().replace("\u00a0", " ")
    assert titulo == pg.evaluate("id => POR_ID.get(id).titulo", aid)
    assert pg.locator("#lateral .p-indice a").count() == 8
    assert pg.locator("#lateral .pc-n").count() == 8                      # cada apartado, numerado y en su tarjeta
    pg.locator('#lateral [data-ir-sec="impacto"]').click()
    pg.wait_for_timeout(800)
    assert pg.locator("#lateral [data-val=real]").count() == 1
    pg.locator("#lateral [data-val=real]").click()
    assert "on" in pg.locator("#lateral [data-val=real]").get_attribute("class")
    # aceptar el plan de la IA crea tres tareas (la primera ya hecha) y el riel lo cuenta
    pg.locator('#lateral [data-ir-sec="plan"]').click()
    pg.locator('#lateral [data-acc="plan"]').click()
    pg.wait_for_function("E.tareas.length === 3")
    pg.wait_for_function("document.querySelector('#riel [data-v=tareas] .n').textContent === '1/3'")
    pg.locator("#lateral [data-cerrar]").click()
    assert pg.locator("#lateral.on").count() == 0

    # Tareas: el plan aceptado está en el tablero y una tarea avanza de columna
    _ir(pg, "tareas")
    assert pg.locator(".kanban .tk").count() == 3
    antes = pg.locator('[data-col="curso"] .tk').count()
    pg.locator('[data-col="pend"] [data-mover]').first.click()
    pg.wait_for_function(f"document.querySelectorAll('[data-col=\"curso\"] .tk').length === {antes + 1}")

    # La red: rebobinar mueve el día y «Hoy» lo devuelve
    _ir(pg, "red")
    hoy = pg.locator("#rb").input_value()
    pg.locator("#rb-play").click()
    pg.wait_for_timeout(600)
    pg.locator("#rb-play").click()
    assert pg.locator("#rb").input_value() != hoy
    pg.locator("#rb-hoy").click()
    assert pg.locator("#rb").input_value() == hoy

    # Tema: el botón del riel cambia a oscuro y se recuerda
    pg.locator("#b-tema").click()
    pg.wait_for_function("document.documentElement.dataset.tema === 'oscuro'")
    assert "oscuro" in pg.evaluate("localStorage.getItem('vigia-cristal')")

    # Asistente: responde en el navegador cuando no hay servidor y cita alertas pulsables
    pg.locator(".bot-btn").click()
    pg.locator("#bot-in").fill("¿Qué tengo que mirar primero?")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".bm.bot-m[data-origen]")
    assert pg.locator(".bm.bot-m[data-origen]").last.get_attribute("data-origen") == "navegador"
    pg.wait_for_selector(".bm-card")
    assert pg.locator(".bm-card").count() >= 1
    pg.keyboard.press("Escape")
    assert errores == []
    pg.context.close()


def test_logo_y_arranque(navegador, url):
    """El catalejo es el logo del riel y el favicon; al abrir la app corre una vez, se puede saltar y no vuelve en la sesión."""
    ctx = navegador.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errores: list[str] = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.goto(f"{url}#inicio")
    pg.wait_for_selector(".arranque .arr-logo svg path", state="attached")   # se redibuja en cada fotograma
    assert pg.locator(".arranque .arr-marca b").inner_text() == "Vigía"
    pg.wait_for_timeout(2500)                                          # gira: el catalejo ya no está en reposo
    # el catalejo se ve de verdad mientras corre (no basta con que exista: una regla de la escena llegó a ocultarlo)
    assert pg.evaluate("""(() => { const g = document.querySelector('.arranque .arr-logo .lg-cuadro');
        return g.children.length > 3 && getComputedStyle(g).visibility === 'visible' && g.getBoundingClientRect().width > 20; })()""")
    assert pg.locator("#riel .logo svg .lg-cuadro path").count() > 3     # el riel lleva el catalejo fijo
    assert pg.evaluate("document.querySelector('link[rel=icon]').href.startsWith('data:image/svg+xml')")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".arranque", state="detached")
    pg.reload()
    pg.wait_for_selector("#vista > *")
    pg.wait_for_timeout(300)
    assert pg.locator(".arranque").count() == 0                           # una vez por sesión
    assert errores == []
    ctx.close()
    # con «reducir movimiento» no aparece
    ctx = navegador.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.goto(f"{url}#inicio")
    pg.wait_for_selector("#vista > *")
    assert pg.locator(".arranque").count() == 0
    ctx.close()


def test_servidor_con_ia(navegador, resultado, tmp_path, monkeypatch):
    """Con `vigia servir` y la IA configurada, el asistente y la explicación los da el servidor y la valoración se guarda."""
    aid = resultado.alertas.sort_values("score", ascending=False).alerta_id.iloc[0]
    # el chat (/api/copilot) llama al modelo: este contesta siempre lo mismo, en su formato JSON
    monkeypatch.setattr(web.genai, "crear_llm", lambda cfg: lambda sistema, usuario: '{"respuesta": "Respuesta del servidor con IA."}')
    monkeypatch.setattr(web.genai, "responder", lambda pregunta, alertas, llm, n=12, idioma="es": {
        "texto": "Respuesta del servidor con IA.", "origen": "ia", "alertas": [aid]})
    monkeypatch.setattr(web.genai, "redactar_alerta", lambda alerta, llm, idioma="es": {"texto": "Explicación redactada en el servidor.", "origen": "ia"})
    resultado.cfg["salida"]["dir"] = str(tmp_path)
    srv = web.crear_servidor(resultado, puerto=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        pg, errores = _pagina(navegador, f"http://127.0.0.1:{srv.server_address[1]}/")
        pg.wait_for_function("SRV.on && SRV.ia")
        pg.locator(".bot-btn").click()
        pg.locator("#bot-in").fill("¿Qué tengo que mirar primero?")
        pg.keyboard.press("Enter")
        pg.wait_for_selector(".bm.bot-m[data-origen=ia]")
        pg.wait_for_function("document.querySelector('.bm.bot-m[data-origen=ia]').textContent.includes('Respuesta del servidor con IA.')")
        assert "IA" in pg.locator("[data-pie-bot]").inner_text()
        pg.keyboard.press("Escape")

        _ir(pg, "alertas")
        pg.locator("#mos .tarj").first.click()
        pg.wait_for_selector("#lateral .p-expl[data-origen=ia]")
        assert pg.locator("#lateral .p-expl").inner_text() == "Explicación redactada en el servidor."
        pg.locator("#lateral [data-val=falsa]").click()
        pg.wait_for_function("[...document.querySelectorAll('.aviso')].some(x => x.textContent.includes('Valoración guardada'))")
        filas = (tmp_path / "feedback.csv").read_text(encoding="utf-8").splitlines()
        assert len(filas) == 2 and filas[1].split(",")[2] == "ruido"
        assert errores == []
        pg.context.close()
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("idioma", ["es", "pt", "it", "en"])
def test_asistente_escribe_en_el_idioma_desde_el_principio(navegador, url, idioma):
    """Mientras se escribe, la respuesta ya es el principio de la versión final: no pasa antes por el español."""
    pg, _ = _pagina(navegador, url)
    pg.evaluate("i => fijarIdioma(i)", idioma)
    for q in pg.evaluate("SUG"):
        final, fotogramas = pg.evaluate("""async q => {
            const n = document.querySelectorAll('.bm-tx').length, vistos = [];
            const inp = document.querySelector('#bot-in'); inp.value = q;
            document.querySelector('.bot-form').requestSubmit();
            for (const t0 = performance.now(); performance.now() - t0 < 10000;) {
                await new Promise(requestAnimationFrame);
                const m = document.querySelectorAll('.bm-tx')[n]; if (!m) continue;
                vistos.push(m.textContent);
                if (m.parentElement.querySelector('.bm-pie')) { await new Promise(requestAnimationFrame); return [m.textContent, vistos]; }
            }
            return ["", vistos];
        }""", q)
        assert final and all(final.startswith(f) for f in fotogramas), (idioma, q, final, fotogramas[:2])
        if idioma == "es" and q.startswith("Simula"):      # simula: ni filtra la lista ni devuelve el informe
            assert "caídas abiertas siguen igual" in final, final


def test_solo_lo_que_hay_en_los_datos(navegador, url):
    """Ni marcas, países, canales o tipos retirados en la interfaz; los códigos, en lenguaje de negocio."""
    pg, errores = _pagina(navegador, url, vista="alertas")
    fijos = pg.evaluate("[...FILTROS.map(f => f[1]), ...SUG, ...GUIA.flat(), ...Object.values(CANALES), $('#filtros').textContent, $('#barra-o').innerHTML, $('.bot-msgs')?.innerText || ''].join(' ')")
    for retirado in ("Popeyes", "Tim Hortons", "Portugal", "Italia", "Para llevar", "Delivery", "tendencia", "Cambio de nivel", "País"):
        assert retirado not in fijos, retirado
    assert pg.locator("#filtros h4").all_text_contents()[:2] == ["Comunidad", "Provincia"]
    _ir(pg, "ajustes")
    assert pg.locator("[data-idi]").count() == 0                         # un solo idioma: sin selector
    assert pg.locator("#vista").inner_text().count("Popeyes") == 0
    assert pg.evaluate("['castilla-y-leon', 'la-coruna', 'comunidad-de-madrid', 'Madrid', null, '-', 'N/D', 'Sin provincia'].map(lugarTxt)") == [
        "Castilla y León", "La Coruña", "Comunidad de Madrid", "Madrid"] + ["Sin ubicación"] * 4
    assert pg.evaluate("['sala', 'domicilio', 'autoking', 'Delivery'].map(canalTxt)") == ["Sala", "Domicilio", "Autoking", "Domicilio"]
    assert not errores


def test_filtros_por_lugar_y_tipo_de_local(navegador, url):
    pg, errores = _pagina(navegador, url, vista="alertas")
    pg.locator("#b-filt2").click()
    # la provincia depende de la comunidad y, si deja de encajar, se quita
    com = pg.evaluate("COMS[0]")
    pg.select_option("[data-fs=com]", com)
    provs = pg.locator("[data-fs=prov] option").all_inner_texts()
    assert provs == ["Todas"] + pg.evaluate("c => provinciasDe(c)", com)
    assert pg.evaluate("listaAlertas().every(x => REST.get(x.a.restaurante_id)?.com === COMS[0])")
    pg.evaluate("E.filtro = { com: COMS[0], prov: 'no existe' }")
    pg.select_option("[data-fs=com]", "")
    assert pg.evaluate("E.filtro.prov") is None
    # escribiendo: lugar, canal, sentido y prioridad a la vez, sin confundir «prioridad baja» con una caída
    f = pg.evaluate("""() => { PROVS.push('Sevilla', 'León'); COMS.push('Castilla y León');
        return ['Sevilla domicilio suben prioridad alta', 'prioridad baja', 'Castilla y León caídas', 'León'].map(q => { const { txt, ...f } = filtroNatural(q); return f; }); }""")
    assert f == [{"prio": "alta", "prov": "Sevilla", "canal": "Domicilio", "dir": 1}, {"prio": "baja"},
                 {"com": "Castilla y León", "dir": -1}, {"prov": "León"}]
    assert not errores


def test_restaurantes_sin_ubicacion(navegador, resultado, tmp_path):
    """Sin provincia no se inventa una posición: fuera del mapa, pero en la tabla, los filtros y las alertas."""
    d = web.datos_front(resultado)
    for r in [x for x in d["rest"] if x["id"] == d["top"][0]["restaurante_id"]]:
        r.update(prov=None, zona=None, tip=None, tam=None, ubi=None, x=None, y=None)
    d["top"][0].update(provincia=None, zona=None)
    html = tmp_path / "sin.html"
    html.write_text(montaje.construir_html(d), encoding="utf-8")
    pg, errores = _pagina(navegador, html.as_uri(), vista="alertas")
    aid = d["top"][0]["alerta_id"]
    assert "Sin ubicación" in pg.locator(f'.tarj[data-id="{aid}"]').inner_text()
    assert pg.evaluate("aplicarFiltro(TOP, { prov: SIN_UBI }).length") >= 1 and pg.evaluate("REGIONES.find(g => g.n === SIN_UBI).k") == 1
    assert pg.evaluate("!EN_MAPA.some(g => g.n === SIN_UBI)")
    assert pg.evaluate("COMUNIDADES.at(-1).n") == "Sin ubicación"
    for vista in ("inicio", "red"):
        _ir(pg, vista)
        assert "Sin ubicación" not in pg.locator(".m-svg").first.text_content()
    pg.evaluate("id => abrirAlerta(id)", aid)
    pg.wait_for_selector("#lateral.on .p-lugar")
    assert pg.locator(".p-lugar").inner_text().endswith("Sin ubicación")
    assert not errores


def test_los_codigos_del_maestro_sin_dato_llegan_vacios():
    assert [web._texto(v) for v in ("fs", "-", "", "N/D", None, float("nan"))] == ["fs", None, None, None, None, None]


@pytest.mark.parametrize("ancho,alto", [(1440, 900), (390, 844)])
def test_patrones_en_varios_locales_en_hoy(navegador, url, ancho, alto):
    """Un patrón del contrato se pinta en Hoy encima de las alertas sueltas: locales, euros y lista de locales."""
    grupo = json.loads((Path(__file__).parent / "fixtures" / "dia.json").read_text(encoding="utf-8"))["grupos"][0]
    pg, errores = _pagina(navegador, url, ancho, alto)
    pg.wait_for_function("DIA.datos")
    pg.evaluate("g => { DIA.datos.grupos = [g]; pintarGrupos(DIA.datos); }", grupo)
    tarjeta = pg.locator(".v-grupos .gr-t")
    assert tarjeta.count() == 1
    texto = tarjeta.inner_text().casefold()
    assert "9" in texto and "locales" in texto and "4.121" in texto and "galicia" in texto
    # el ranking de impacto de la derecha incluye el patrón
    assert pg.locator(".gr-rank .gr-rk.es-g").count() == 1
    # encima de «Qué mirar hoy»
    assert pg.evaluate("document.querySelector('.v-grupos').compareDocumentPosition(document.querySelector('.v-lista')) & Node.DOCUMENT_POSITION_FOLLOWING")
    assert pg.locator(".gr-det").is_hidden()
    pg.locator("[data-gr-ver]").click()
    assert pg.locator(".gr-det").is_visible()
    assert not _desbordes(pg, ancho)
    assert pg.evaluate("document.documentElement.scrollWidth") <= ancho
    assert not errores, errores


def _historico(pg):
    pg.locator(".pest-al [data-modo=tabla]").click()
    pg.wait_for_selector("#hi-t table, #hi-t .vacio")


@pytest.mark.parametrize("ancho,alto", [(1440, 900), (390, 844)])
def test_historico_sin_servidor(navegador, url, ancho, alto):
    """Abierta como fichero: tabla con las alertas de la app, filtros, interruptor, detalle y CSV."""
    pg, errores = _pagina(navegador, url, ancho, alto, vista="alertas")
    _historico(pg)
    total = pg.evaluate("filtrarLocal().length")
    assert total > 0
    assert pg.locator("#hi-t tbody tr").count() == min(total, 50)
    assert pg.evaluate("filtrarLocal().every(x => x.fecha <= D.hasta)")
    assert not _desbordes(pg, ancho)
    assert pg.evaluate("document.documentElement.scrollWidth") <= ancho

    pg.locator(".hi-sw").click()
    pg.wait_for_function("H.importantes && H.filas.every(x => x.prioridad === 'alta')")
    pg.locator(".hi-sw").click()
    pg.wait_for_function("!H.importantes")
    rid = pg.evaluate("H.filas[0].restaurante_id")
    pg.locator("#hi-q").fill(rid)
    pg.wait_for_function("r => H.q === r && H.filas.length && H.filas.every(x => x.restaurante_id === r)", arg=rid)
    pg.locator("#hi-orden").select_option("fecha")
    pg.wait_for_function("H.orden === 'fecha' && H.filas.every((x, i, xs) => !i || xs[i - 1].fecha >= x.fecha)")

    with pg.expect_download() as d:
        pg.locator("#hi-csv").click()
    lineas = open(d.value.path(), encoding="utf-8-sig").read().splitlines()
    assert lineas[0] == "restaurante_id,fecha,canal,tipo,score,impacto_eur,prioridad,explicacion,recomendacion"
    assert len(lineas) - 1 == pg.evaluate("filtrarLocal().length")

    pg.locator("#hi-t tbody tr").first.click()
    pg.wait_for_selector("#lateral.on")
    assert not errores, errores


def test_historico_con_api(navegador, resultado, tmp_path, monkeypatch):
    """Con `vigia servir`, la tabla consulta /api/historico hasta el día simulado y la fila abre su ficha."""
    datos_front = web.datos_front
    monkeypatch.setattr(web, "datos_front", lambda res: {**datos_front(res), "sinteticos": True})
    srv = web.crear_servidor(resultado, puerto=0, directorio_api=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        pg, errores = _pagina(navegador, f"http://127.0.0.1:{srv.server_address[1]}/")
        pg.wait_for_function("SRV.on")
        pg.wait_for_function("DIA.datos?.filas[0]?.api && BARAJA?.[0]?._api")
        fila = pg.evaluate("DIA.datos.filas[0]")
        assert fila["puntos"] == 85.2 and fila["nivel"] == "alta"
        assert "prioridad alta · 85.2" in pg.locator(".carta-b .num-paso").first.inner_text().casefold()
        assert pg.locator("#hoy-lista [data-fila] .anillo-p b").first.inner_text() == "85.2"
        alertas = pg.get_by_role("button", name="6 alertas del último día")
        alertas.click()
        assert pg.locator("#hoy-atipicos").evaluate("(el) => document.activeElement === el")
        assert "Del día" in pg.locator("#hoy-lista .pl-eur").first.inner_text()
        assert "Tickets" in pg.locator("#hoy-lista .pl-pct").all_inner_texts()[-1]
        _ir(pg, "alertas")
        antes = len(errores)  # la carga servida ya trae un 404 propio; aquí cuenta lo que añade el histórico
        _historico(pg)
        pg.wait_for_function("H.origen && H.origen.api && H.filas.length")
        dia = pg.evaluate("H.dia")
        assert pg.evaluate("d => H.filas.every(x => x.fecha <= d)", dia)
        assert pg.evaluate("H.total") == pg.locator("#hi-t tbody tr").count()
        columnas = pg.locator("#hi-t th").all_text_contents()
        assert "Desviación" in columnas and "Score" not in columnas and "Recomendación" not in columnas
        pg.locator("#hi-canal").select_option("sala")
        pg.wait_for_function("H.canal === 'sala' && H.filas.every(x => x.canal === 'sala')")
        pg.locator("#hi-t tbody tr").first.click()
        pg.wait_for_selector("#lateral.on")
        pg.wait_for_selector("#ps-grafico svg")
        assert pg.locator("#lateral .p-top .anillo-p b").inner_text() == "85.2"
        desglose = pg.locator("#lateral [data-desglose]").inner_text()
        assert "85.2 de 100 · prioridad alta" in desglose and "+44.9" in desglose
        assert pg.locator("#ps-resumen .p-rec").is_visible()
        assert pg.locator("#lateral .p-rec").count() == 1
        assert "1.795" in pg.locator("#ps-impacto .p-eur").inner_text()
        assert "Diferencia en ventas del" in pg.locator("#ps-impacto .p-eur").inner_text()
        comprobaciones = pg.locator("#ps-ruido .p-ruido")
        assert comprobaciones.locator("li").first.is_hidden()
        comprobaciones.locator("summary").click()
        assert comprobaciones.locator("li").first.is_visible()
        assert pg.locator("#lateral [data-sim], #lateral [data-w]").count() == 0
        assert "Proyección" not in pg.locator("#ps-fuentes").inner_text()
        assert not errores[antes:], errores
    finally:
        srv.shutdown()


def test_hoy_es_el_estado_actual_con_los_cambios_abiertos(navegador, resultado, tmp_path):
    """Hoy no navega por días y enseña los cambios y zonas abiertos (D.tipos), con su ficha. Datos inventados."""
    datos = web.datos_front(resultado)
    rid, hoy = datos["rest"][0]["id"], datos["hoy"]
    n = 60
    serie = {"i0": hoy - n + 1, "r": [1000 if i < 30 else 700 for i in range(n)], "e": [1000] * n}
    base = {"ambito": "local", "rid": rid, "canal": "sala", "com": "norte", "prov": "norte", "sube": False,
            "t0": hoy - 29, "td": hoy - 20, "t1": hoy, "dias": 30, "abierta": True, "pct": -30.0, "eur": -9000,
            "locales": 1, "en_zona": False, "revisar": "Qué cambió ese día.", **serie,
            "semanal": {"umbral": 27.5, "semanas": 2, "t": hoy - 10, "dias": 10, "eur": 3000}}
    datos["tipos"] = [
        {**base, "id": "C0001", "tipo": "cambio_nivel", "titulo": "Sala de prueba: vende un 30 % menos", "texto": "Texto."},
        {**base, "id": "C0002", "tipo": "cambio_tendencia", "en_zona": True, "titulo": "Dentro de su zona", "texto": "T."},
        {"id": "C0003", "tipo": "movimiento_zona", "ambito": "comunidad", "rid": None, "canal": None, "com": "norte",
         "prov": None, "sube": False, "t0": hoy - 20, "td": hoy - 6, "t1": hoy, "dias": 21, "abierta": True,
         "pct": -6.0, "eur": -20000, "locales": 6, "en_zona": False, "revisar": "Algo común.",
         "semA": [hoy - 7 * k for k in range(8, 0, -1)], "sem": [1, 0, -1, 2, 0, -6, -7, -6],
         "titulo": "Norte: toda la comunidad vende un 6 % menos", "texto": "Texto de zona."},
    ]
    ruta = tmp_path / "app.html"
    ruta.write_text(montaje.construir_html(montaje.datos_autonomos(datos)), encoding="utf-8")
    pg, errores = _pagina(navegador, ruta.as_uri())
    pg.wait_for_selector("#hoy-ahora .ah-c")
    assert pg.locator("[data-dia]").count() == 0                 # sin flechas de día
    assert "Datos hasta" in pg.locator("#hoy-f").inner_text()
    # el cambio dentro de su zona no se cuenta aparte
    assert pg.locator("#hoy-ahora .ah-c").count() == 2
    pg.get_by_role("button", name="2 cambios sostenidos abiertos").click()
    assert pg.locator("#hoy-ahora").evaluate("(el) => document.activeElement === el")
    assert "Todo 2" in pg.locator(".ah-seg").inner_text()
    pg.locator(".ah-seg [data-ah=movimiento_zona]").click()
    assert pg.locator("#hoy-ahora .ah-c").count() == 1
    pg.locator("#hoy-ahora .ah-c").first.click()
    pg.wait_for_selector("#ficha-tipo[open]")
    assert "Algo común." in pg.locator("#ficha-tipo").inner_text()
    pg.keyboard.press("Escape")
    pg.locator(".ah-seg [data-ah=cambio_nivel]").click()
    pg.locator("#hoy-ahora .ah-c").first.click()
    pg.wait_for_selector("#ficha-tipo[open] .ah-f-sem")
    assert "10 días antes" in pg.locator("#ficha-tipo .ah-f-sem").inner_text()
    pg.keyboard.press("Escape")
    _ir(pg, "alertas")
    assert pg.locator("#mos .ah-c").count() == 2
    assert errores == []
    pg.context.close()
