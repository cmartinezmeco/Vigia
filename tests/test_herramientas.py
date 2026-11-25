"""Herramientas del chatbot: cifras correctas, parámetros cerrados, avisos claros y nada del futuro."""
import copy
import json
from pathlib import Path

import pytest

from vigia import contrato, genai
from vigia.herramientas import DEFINICIONES, MAX_FILAS, Fuente, Herramientas, esquemas, respaldo

EJEMPLOS = Path(__file__).parent / "fixtures"
HOY = "2026-09-30"
VALIDAS = {
    "resumen_dia": {}, "buscar_alertas": {"canal": "domicilio"}, "detalle_alerta": {"alerta_id": "R901-domicilio-20260930"},
    "serie_restaurante": {"restaurante": "R901", "canal": "domicilio"},
    "comparar_restaurantes": {"restaurantes": ["R901", "R902", "R904"], "canal": "domicilio"},
    "comparar_canales": {"restaurante": "R901"}, "ranking": {"agrupar": "provincia", "por": "perdido"},
    "estado_calendario": {"provincia": "Madrid"}, "definir_termino": {"termino": "impacto"}}


@pytest.fixture
def fuente():
    return Fuente.desde_ejemplos(EJEMPLOS)


@pytest.fixture
def h(fuente):
    return Herramientas(fuente)


@pytest.mark.parametrize("nombre", sorted(DEFINICIONES))
def test_cada_herramienta_responde_con_la_misma_forma(h, nombre):
    r = h.ejecutar(nombre, VALIDAS[nombre])
    assert set(r) == {"herramienta", "argumentos", "aviso", "datos", "texto", "fuentes", "tarjetas", "grafico"}
    assert r["aviso"] is None and r["texto"] and r["datos"] and r["fuentes"]
    json.dumps(r, allow_nan=False)
    # encaja tal cual en la respuesta de /api/copilot
    assert contrato.validar_respuesta("copilot", {
        "dia_simulado": HOY, "texto": r["texto"], "origen": "plantilla", "aviso": None, "tarjetas": r["tarjetas"], "grafico": r["grafico"],
        "herramientas": [{"nombre": r["herramienta"], "argumentos": r["argumentos"]}]}) == []
    # el texto propio pasa el control de cifras de la IA
    assert genai.cifras_no_respaldadas(r["texto"], respaldo(r)) == set()


def test_los_esquemas_son_cerrados():
    assert {e["function"]["name"] for e in esquemas()} == set(DEFINICIONES) == set(VALIDAS)
    for e in esquemas():
        p = e["function"]["parameters"]
        assert p["additionalProperties"] is False and set(p["required"]) <= set(p["properties"]) and e["function"]["description"]
        for v in p["properties"].values():
            assert v["type"] != "string" or "enum" in v or "pattern" in v or "maxLength" in v
            assert v["type"] != "integer" or "maximum" in v


# ------------------------------------------------------------------ cifras
def test_resumen_coincide_con_el_ejemplo_de_la_api(h):
    d, r = h.ejecutar("resumen_dia")["datos"], json.loads((EJEMPLOS / "dia.json").read_text(encoding="utf-8"))["resumen"]
    assert {k: d[k] for k in r} == r


def test_resumen_de_un_dia_sin_alertas(h):
    r = h.ejecutar("resumen_dia", {"fecha": "2026-08-03"})
    assert r["aviso"] is None and r["datos"]["alertas"] == 0 and "no hay alertas" in r["texto"]


def test_buscar_filtra_ordena_y_limita(h, fuente):
    r = h.ejecutar("buscar_alertas", {"desde": "2026-08-02", "limite": 3})
    assert r["datos"]["total"] == 20 and len(r["datos"]["alertas"]) == len(r["tarjetas"]) == 3
    assert "se muestran 3" in r["texto"]
    puntos = [a["prioridad_puntos"] for a in r["datos"]["alertas"]]
    assert puntos == sorted(puntos, reverse=True)
    f = h.ejecutar("buscar_alertas", {"desde": "2026-08-02", "tipo": "caida", "canal": "sala", "provincia": "BARCELONA"})
    esperadas = {a["alerta_id"] for a in fuente.alertas if a["restaurante_id"] == "R903" and a["tipo"] == "caida"}
    assert {a["alerta_id"] for a in f["datos"]["alertas"]} == esperadas
    assert h.ejecutar("buscar_alertas")["datos"]["desde"] == "2026-09-03"                    # 28 días por defecto


def test_serie_usa_solo_dias_comparables(h, fuente):
    r = h.ejecutar("serie_restaurante", {"restaurante": "r903", "canal": "sala", "dias": 60})
    ps = [p for p in fuente.series["R903", "sala"] if p["evaluable"]]
    real, esp = sum(p["ventas"] for p in ps), sum(p["ventas_esperadas"] for p in ps)
    assert r["datos"]["resumen"]["dias"] == 57 and r["datos"]["dias_sin_ventas"] == 2          # 60 menos 2 huecos y un festivo
    assert r["datos"]["resumen"]["desviacion_pct"] == round((real / esp - 1) * 100, 1)
    assert len(r["grafico"]["etiquetas"]) == 60 and None in r["grafico"]["series"][0]["valores"]
    t = h.ejecutar("serie_restaurante", {"restaurante": "R903", "canal": "sala", "metrica": "tickets"})
    assert t["grafico"]["unidad"] == "tickets" and "tickets frente a" in t["texto"]


def test_comparar_avisa_de_los_importes_y_de_quien_no_tiene_el_canal(h):
    r = h.ejecutar("comparar_restaurantes", {"restaurantes": ["R901", "R903", "R904"], "canal": "autoking"})
    assert r["datos"]["sin_datos"] == ["R903"] and [x["restaurante_id"] for x in r["datos"]["filas"]]
    assert "€" not in r["texto"] and any("escalados" in f for f in r["fuentes"])
    c = h.ejecutar("comparar_canales", {"restaurante": "R905"})
    assert [x["canal"] for x in c["datos"]["filas"]] == ["sala", "domicilio"]


def test_ranking(h, fuente):
    r = h.ejecutar("ranking", {"agrupar": "restaurante", "por": "perdido", "dias": 60, "limite": 2})
    total = {}
    for a in fuente.alertas:
        total[a["restaurante_id"]] = total.get(a["restaurante_id"], 0) + min(0, a["impacto_eur"])
    peor = min(total, key=total.get)
    assert r["datos"]["filas"][0] == {**r["datos"]["filas"][0], "grupo": peor, "perdido": round(total[peor], 2)}
    assert len(r["datos"]["filas"]) == 2 and r["datos"]["total_grupos"] == 5
    p = h.ejecutar("ranking", {"agrupar": "provincia", "por": "alertas", "dias": 60})
    assert sum(x["alertas"] for x in p["datos"]["filas"]) == 20 and "sin ubicación" in [x["grupo"] for x in p["datos"]["filas"]]


def test_calendario(h, fuente):
    assert h.ejecutar("estado_calendario", {"provincia": "madrid", "fecha": "2026-08-15"})["datos"]["motivo"] == "Festivo nacional"
    assert h.ejecutar("estado_calendario", {"provincia": "madrid"})["datos"]["explicado"] is False
    fuente.calendario = {"madrid": {"2026-09-29": "Festivo local"}}
    assert "Festivo local" in Herramientas(fuente).ejecutar("estado_calendario", {"provincia": "Madrid", "fecha": "2026-09-29"})["texto"]


def test_un_cierre_de_un_local_no_es_calendario(h):
    r = h.ejecutar("estado_calendario", {"provincia": "barcelona", "fecha": "2026-08-24"})      # R903 sin ventas ese día
    assert r["aviso"] and r["datos"] == {}


# ------------------------------------------------------------------ el futuro no existe
@pytest.mark.parametrize("nombre", sorted(DEFINICIONES))
def test_nada_posterior_al_dia_simulado(fuente, nombre):
    dia = "2026-09-15"
    args = dict(VALIDAS[nombre])
    if nombre == "detalle_alerta":
        args = {"alerta_id": "R903-sala-20260823"}
    r = Herramientas(fuente, dia).ejecutar(nombre, args)
    futuras = [f for f in __import__("re").findall(r"2026-\d\d-\d\d", json.dumps(r)) if f > dia]
    assert futuras == []
    # y da lo mismo que si los datos posteriores no existieran
    corte = Fuente([a for a in fuente.alertas if a["fecha"] <= dia], fuente.restaurantes,
                   {k: [p for p in ps if p["fecha"] <= dia] for k, ps in fuente.series.items()})
    assert Herramientas(corte, dia).ejecutar(nombre, args) == r


def test_pedir_el_futuro_se_explica(fuente):
    h = Herramientas(fuente, "2026-09-15")
    assert "aún no hay datos" in h.ejecutar("resumen_dia", {"fecha": HOY})["aviso"]
    assert "aún no hay datos" in h.ejecutar("buscar_alertas", {"hasta": HOY})["aviso"]
    assert "No encuentro" in h.ejecutar("detalle_alerta", {"alerta_id": "R901-domicilio-20260930"})["aviso"]


# ------------------------------------------------------------------ peticiones imposibles
@pytest.mark.parametrize("nombre, args, dice", [
    ("ejecutar_sql", {"q": "select *"}, "No tengo"), ("__init__", {}, "No tengo"), (None, {}, "No tengo"),
    ("resumen_dia", {"fecha": "ayer"}, "fecha"), ("resumen_dia", {"fecha": "2026-02-30"}, "exista"),
    ("resumen_dia", {"fecha": "2020-01-01"}, "empiezan"), ("resumen_dia", {"codigo": "x"}, "parámetro"), ("resumen_dia", [1], "formato"),
    ("buscar_alertas", {"canal": "delivery"}, "Opciones"), ("buscar_alertas", {"limite": 500}, "entre 1 y"),
    ("buscar_alertas", {"limite": True}, "formato"), ("buscar_alertas", {"provincia": "Atlántida"}, "No hay restaurantes"),
    ("buscar_alertas", {"desde": "2026-09-20", "hasta": "2026-09-10"}, "posterior"),
    ("serie_restaurante", {"restaurante": "R999", "canal": "sala"}, "No existe"), ("serie_restaurante", {"canal": "sala"}, "Falta"),
    ("serie_restaurante", {"restaurante": "R903", "canal": "autoking"}, "Sus canales: sala"),
    ("serie_restaurante", {"restaurante": "R901; drop table", "canal": "sala"}, "no vale"),
    ("comparar_restaurantes", {"restaurantes": ["R901"], "canal": "sala"}, "de 2 a 5"),
    ("comparar_restaurantes", {"restaurantes": ["R901", "r901"], "canal": "sala"}, "distintos"),
    ("comparar_restaurantes", {"restaurantes": ["R903", "R905"], "canal": "autoking"}, "Ninguno"),
    ("ranking", {"agrupar": "zona", "por": "alertas"}, "Opciones"), ("definir_termino", {"termino": "z-score"}, "Opciones")])
def test_los_avisos_son_claros(h, nombre, args, dice):
    r = h.ejecutar(nombre, args)
    assert dice in r["aviso"] and r["texto"] == r["aviso"] and r["tarjetas"] == [] and r["grafico"] is None


def test_sugiere_un_lugar_parecido(h):
    assert "barcelona" in h.ejecutar("buscar_alertas", {"provincia": "Barcelona capital"})["aviso"]


def test_sin_filtros_posibles_no_falla(h):
    r = h.ejecutar("buscar_alertas", {"restaurante": "R905", "canal": "autoking", "comunidad": None})
    assert r["aviso"] is None and r["datos"]["total"] == 0 and "No hay alertas" in r["texto"]


def test_no_modifica_los_datos(fuente):
    antes = copy.deepcopy((fuente.alertas, fuente.series))
    h = Herramientas(fuente)
    for n, a in VALIDAS.items():
        h.ejecutar(n, a)
    assert (fuente.alertas, fuente.series) == antes


def test_el_limite_de_filas_se_respeta(h):
    r = h.ejecutar("buscar_alertas", {"desde": "2026-08-02", "limite": MAX_FILAS})
    assert len(r["datos"]["alertas"]) <= MAX_FILAS


def test_los_textos_no_llevan_jerga(h):
    for n, a in VALIDAS.items():
        t = h.ejecutar(n, a)["texto"].lower()
        for p in ("z-score", "outlier", "baseline", "residuo", "desviación típica", "modelo", "mad"):
            assert f" {p} " not in f" {t} ", (n, p)
