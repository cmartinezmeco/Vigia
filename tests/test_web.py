import json
import os
import gzip
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from vigia import api, contrato, web
from vigia.montaje import datos_autonomos


def _post(base, ruta, datos):
    req = urllib.request.Request(base + ruta, data=json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def _get(base, ruta):
    with urllib.request.urlopen(base + ruta, timeout=20) as r:
        return json.loads(r.read())


@pytest.mark.skipif(os.environ.get("VIGIA_PROBAR_CLAUDE") != "1", reason="Prueba opcional con Claude de IndesIA")
def test_chat_con_claude_real(resultado, tmp_path, monkeypatch):
    from vigia import genai
    from vigia.config import RAIZ

    monkeypatch.setattr(os, "environ", os.environ.copy())
    genai.cargar_entorno_local(RAIZ / ".env.local")
    srv = web.crear_servidor(resultado, puerto=0, directorio_api=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert _get(base, "/api/interfaz/estado")["proveedor"] == "claude-indesia"
        aid = resultado.alertas.alerta_id.iloc[0]
        r = _post(base, "/api/interfaz/copilot", {"alerta_id": aid, "pregunta":
            "¿Qué conviene revisar? Resume la recomendación en una frase sin importes ni porcentajes."})
        assert r["origen"] == "ia", r.get("aviso")
        assert r["texto"] and aid in r["alertas"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_servidor_responde(resultado, tmp_path):
    resultado.cfg["salida"]["dir"] = str(tmp_path)
    srv = web.crear_servidor(resultado, puerto=0, directorio_api=tmp_path / "rbe")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/", timeout=20) as r:
            html = r.read()
            assert html.startswith(b"<!DOCTYPE html>")
            assert b"/api/interfaz" in html and b"window.__VIGIA__ = {" not in html
        peticion = urllib.request.Request(base + "/api/interfaz", headers={"Accept-Encoding": "gzip;q=0.8"})
        with urllib.request.urlopen(peticion, timeout=20) as r:
            assert r.headers["Content-Encoding"] == "gzip"
            assert json.loads(gzip.decompress(r.read()))["hoy"] >= 0
        with urllib.request.urlopen(base + "/assets/app.css", timeout=20) as r:
            assert b"/assets/robot-batido.webp" in r.read()
        with urllib.request.urlopen(base + "/favicon.ico", timeout=20) as r:   # el navegador lo pide solo (#109)
            assert r.status == 204 and r.read() == b""
        with urllib.request.urlopen(base + "/api/estado", timeout=20) as r:
            estado = json.loads(r.read())
        assert estado["servidor"] is True and estado["ia"] is False
        r = _post(base, "/api/interfaz/copilot", {"pregunta": "¿Qué caídas hay en Delivery?"})
        assert r["origen"] == "plantilla" and r["alertas"]
        aid = resultado.alertas.alerta_id.iloc[0]
        assert _post(base, "/api/explicar", {"alerta_id": aid})["origen"] == "plantilla"
        assert _post(base, "/api/interfaz/feedback", {"alerta_id": aid, "valor": "util"})["guardado"] is True
        assert aid in (tmp_path / "feedback.csv").read_text(encoding="utf-8")
    finally:
        srv.shutdown()
        srv.server_close()


def test_api_contrato_usa_el_dia_simulado_y_pagina(resultado, tmp_path):
    resultado.cfg["salida"]["dir"] = str(tmp_path)
    srv = web.crear_servidor(resultado, puerto=0, directorio_api=tmp_path / "sin-parquet")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        estado = _get(base, "/api/estado")
        assert estado["sinteticos"] is True
        assert contrato.validar_respuesta("estado", estado) == []
        dia = "2026-09-29"
        opciones = f"fecha={dia}&canal=sala&orden=fecha&por_pagina=1"
        p1 = _get(base, f"/api/historico?{opciones}")
        p2 = _get(base, f"/api/historico?{opciones}&pagina=2")
        assert contrato.validar_respuesta("historico", p1, dia) == []
        assert p1["total"] == p2["total"] > 1
        assert len(p1["alertas"]) == len(p2["alertas"]) == 1
        assert p1["alertas"][0]["alerta_id"] != p2["alertas"][0]["alerta_id"]
        assert p1["alertas"][0]["fecha"] >= p2["alertas"][0]["fecha"]
        assert p1["alertas"][0]["canal"] == "sala"
        a = p1["alertas"][0]
        rid = a["restaurante_id"]
        for nombre, consulta in {
            "dia": f"fecha={dia}", "serie": f"fecha={dia}&restaurante={rid}&canal=sala",
            "restaurante": f"fecha={dia}&id={rid}", "red": f"fecha={dia}",
        }.items():
            assert contrato.validar_respuesta(nombre, _get(base, f"/api/{nombre}?{consulta}"), dia) == []
        respuesta = _post(base, "/api/copilot", {"fecha": dia, "pregunta": "¿Qué pasó?", "alerta_id": a["alerta_id"]})
        assert contrato.validar_respuesta("copilot", respuesta, dia) == []
        assert respuesta["herramientas"][0]["nombre"] == "detalle_alerta"
        assert _post(base, "/api/feedback", {"fecha": dia, "alerta_id": a["alerta_id"], "valor": "util"}) == {"guardado": True}
        for ruta, estado_http in (("/api/dia?fecha=2027-01-01", 400),
                                  ("/api/serie?fecha=2026-09-29&hasta=2026-09-30&restaurante=R901&canal=sala", 400),
                                  ("/api/restaurante?id=R999", 404), ("/api/historico?por_pagina=201", 400),
                                  ("/api/red?fecha=2026-09-29&hasta=2026-09-30", 400)):
            with pytest.raises(urllib.error.HTTPError) as exc:
                _get(base, ruta)
            assert exc.value.code == estado_http
            assert contrato.validar_respuesta("error", json.loads(exc.value.read())) == []
    finally:
        srv.shutdown()
        srv.server_close()


def test_api_lee_parquet_cuando_existe_y_rechaza_un_historico_incompleto(tmp_path):
    pa = pytest.importorskip("pyarrow")
    from pyarrow import parquet

    fuente = api.DatosAPI(tmp_path)
    (tmp_path / "simulacion.json").write_text("{}", encoding="utf-8")
    with pytest.raises(api.ErrorAPI) as exc:
        api.DatosAPI(tmp_path)
    assert exc.value.estado == 503 and "vigia detectar" in exc.value.que_hacer
    for n, filas in fuente.ejemplos.items():
        parquet.write_table(pa.Table.from_pylist(filas), tmp_path / f"{n}.parquet")
    con_parquet = api.DatosAPI(tmp_path)
    assert con_parquet.estado()["sinteticos"] is False
    assert con_parquet.dia("2026-09-29") == fuente.dia("2026-09-29")
    assert con_parquet.historico(fecha="2026-09-29") == fuente.historico(fecha="2026-09-29")
    assert con_parquet.red(fecha="2026-09-29") == fuente.red(fecha="2026-09-29")


def test_api_red_suma_la_red_dia_a_dia_sin_mirar_el_futuro():
    fuente = api.DatosAPI(Path("no-existe"))
    dia = "2026-09-29"
    r = fuente.red(fecha=dia, desde="2026-09-01")
    assert contrato.validar_respuesta("red", r, dia) == []
    assert r["puntos"][0]["fecha"] == "2026-09-01" and r["puntos"][-1]["fecha"] == dia
    # el último día cuadra con las alertas y los puntos del día
    ultimo, d = r["puntos"][-1], fuente.dia(dia)
    assert ultimo["alertas"] == d["resumen"]["alertas"] == ultimo["caidas"] + ultimo["subidas"]
    puntos = [p for p in fuente.ejemplos["series"] if p["fecha"] == dia and p["ventas"] is not None
              and p["evaluable"] and p["ventas_esperadas"] is not None]
    assert ultimo["ventas"] == pytest.approx(sum(p["ventas"] for p in puntos), abs=0.01)
    assert ultimo["desviacion_pct"] == pytest.approx(
        (sum(p["ventas"] for p in puntos) / sum(p["ventas_esperadas"] for p in puntos) - 1) * 100, abs=0.01)
    # cada local, con sus alertas del día simulado; lo posterior no cambia nada
    assert sum(x["alertas"] for x in r["locales"]) == d["resumen"]["alertas"]
    assert fuente.red(fecha=dia, desde="2026-09-01") == r


def test_api_disponible_sin_resultados_del_front_antiguo(tmp_path):
    srv = web.crear_servidor(None, puerto=0, directorio_api=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert _get(base, "/api/estado")["sinteticos"] is True
        with pytest.raises(urllib.error.HTTPError) as exc:
            _get(base, "/api/interfaz")
        assert exc.value.code == 503
        assert "vigia detectar" in json.loads(exc.value.read())["que_hacer"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_html_autonomo_mantiene_solo_alertas_y_contadores_del_ultimo_dia():
    datos = {"hoy": 2, "top": [{"alerta_id": "vieja", "td": 1}, {"alerta_id": "nueva", "td": 2}],
             "todas": [["vieja", "local", 1, 1, 1], ["nueva", "local", 2, 2, 2]],
             "win": {"vieja": {}, "nueva": {}}, "rest": [{"id": "local", "ab": 2}],
             "mat": [{"id": "local", "ab": 2}]}
    copia = datos_autonomos(datos)
    assert set(copia["win"]) == {"nueva"}
    assert copia["todas"] == datos["todas"][1:]
    assert copia["rest"][0]["ab"] == copia["mat"][0]["ab"] == 1
    assert datos["rest"][0]["ab"] == 2
