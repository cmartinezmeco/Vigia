"""El contrato se sostiene: los ejemplos lo cumplen, los errores se detectan y los comandos están dados de alta."""
import copy
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

from vigia import cli, contrato, explicados
from vigia.contrato import alerta_id, validar, validar_alerta, validar_peticion, validar_respuesta

EJEMPLOS = Path(__file__).parent / "fixtures"


def ejemplo(nombre):
    return json.loads((EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8"))


@pytest.fixture
def alerta():
    return ejemplo("alertas")[0]


# ------------------------------------------------------------------ ejemplos
@pytest.mark.parametrize("nombre", sorted(contrato.RESPUESTAS))
def test_cada_respuesta_tiene_un_ejemplo_valido(nombre):
    assert validar_respuesta(nombre, ejemplo(nombre)) == []


def test_tamano_de_los_ejemplos():
    al, rest, ser = ejemplo("alertas"), ejemplo("restaurantes"), ejemplo("series")
    assert len(al) == 20 and len(rest) == 5 and {len(s["puntos"]) for s in ser} == {60}
    assert len({a["alerta_id"] for a in al}) == 20
    for a in al:
        assert validar_alerta(a) == []
    for r in rest:
        assert validar(r, contrato.RESTAURANTE) == []
    for s in ser:
        assert validar_respuesta("serie", {"dia_simulado": "2026-09-30", **s}) == []


def test_los_ejemplos_cubren_los_casos_dificiles():
    al, ser = ejemplo("alertas"), ejemplo("series")
    assert {a["tipo"] for a in al} == set(contrato.TIPOS)
    assert {a["canal"] for a in al} == set(contrato.CANALES)
    assert {a["metrica"] for a in al} == set(contrato.METRICAS)
    assert {a["estado"] for a in al} == set(contrato.ESTADOS)
    assert {a["prioridad"] for a in al} == set(contrato.NIVELES)
    assert any(a["tipo"] == "subida" and a["impacto_eur"] < 0 for a in al)          # suben tickets, no ventas
    assert any(r["provincia"] is None for r in ejemplo("restaurantes"))             # sin datos de maestro
    puntos = [p for s in ser for p in s["puntos"]]
    assert any(p["ventas"] is None for p in puntos) and any(not p["evaluable"] and p["ventas"] for p in puntos)
    assert {p["alerta_id"] for p in puntos if p["alerta_id"]} == {a["alerta_id"] for a in al}


def test_los_ejemplos_son_inventados_y_reproducibles():
    spec = importlib.util.spec_from_file_location("generar_ejemplos", EJEMPLOS / "generar.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    for nombre, obj in gen.ejemplos().items():
        assert (EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8") == gen.texto(obj), f"regenera {nombre}.json"
    assert all(int(r["restaurante_id"][1:]) > 549 for r in ejemplo("restaurantes"))  # fuera del rango del reto


# ------------------------------------------------------------------ errores que hay que detectar
@pytest.mark.parametrize("campo, valor", [
    ("canal", "Sala"), ("tipo", "caída"), ("restaurante_id", "R1"), ("fecha", "30/09/2026"), ("fecha", "2026-02-30"),
    ("score", None), ("score", "0,9"), ("score", float("nan")), ("score", True), ("prioridad", "Alta"),
    ("prioridad_puntos", 101), ("ventas", -1), ("metrica", "ticket_medio"), ("motivos", "ninguno"),
    ("motivos", [{"regla": "lluvia", "descartado": True, "texto": ""}]), ("canales_afectados", ["TOTAL"])])
def test_detecta_valores_incorrectos(alerta, campo, valor):
    assert validar_alerta({**alerta, campo: valor})


def test_detecta_campos_de_mas_y_de_menos(alerta):
    sin = {k: v for k, v in alerta.items() if k != "recomendacion"}
    assert validar_alerta(sin) == ["alerta.recomendacion: falta"]
    assert validar_alerta({**alerta, "causa": "lluvia"}) == ["alerta.causa: no está en el contrato"]
    assert validar_alerta({k: v for k, v in alerta.items() if k != "contexto"}) == []        # opcional


def test_detecta_incoherencias(alerta):
    assert any("impacto_eur" in p for p in validar_alerta({**alerta, "impacto_eur": alerta["impacto_eur"] + 1}))
    assert any("alerta_id" in p for p in validar_alerta({**alerta, "fecha": "2026-01-01"}))
    otro = "subida" if alerta["tipo"] == "caida" else "caida"
    assert any("signo" in p for p in validar_alerta({**alerta, "tipo": otro}))
    assert any("su propio canal" in p for p in validar_alerta({**alerta, "canales_afectados": [alerta["canal"]]}))


def test_nada_posterior_al_dia_simulado():
    r = ejemplo("historico")
    assert validar_respuesta("historico", r, "2026-09-30") == []
    r["dia_simulado"] = "2026-09-15"
    problemas = validar_respuesta("historico", r, "2026-09-15")
    assert problemas and all("posterior al día simulado" in p for p in problemas)
    assert "dia_simulado: no es el que se pidió" in validar_respuesta("estado", ejemplo("estado"), "2026-09-15")
    s = ejemplo("serie")
    s["puntos"].append({**s["puntos"][-1], "fecha": "2026-10-01", "alerta_id": None})
    assert any("posterior" in p for p in validar_respuesta("serie", s))


def test_reglas_de_cada_respuesta():
    d = ejemplo("dia")
    d["alertas"].reverse()
    assert "alertas: no van de más a menos prioridad" in validar_respuesta("dia", d)
    s = ejemplo("serie")
    del s["puntos"][5]
    assert "puntos: faltan días o están desordenados" in validar_respuesta("serie", s)
    c = ejemplo("copilot")
    c["grafico"]["series"][0]["valores"].pop()
    assert any("uno por etiqueta" in p for p in validar_respuesta("copilot", c))
    vacia = {"dia_simulado": "2026-09-30", "restaurante_id": "R901", "canal": "sala", "puntos": []}
    assert validar_respuesta("serie", vacia) == []


def test_validar_no_modifica_lo_que_recibe():
    d = ejemplo("dia")
    antes = copy.deepcopy(d)
    validar_respuesta("dia", d)
    assert d == antes


# ------------------------------------------------------------------ peticiones y coherencia con el resto
def test_peticiones():
    assert set(contrato.PETICIONES) == set(contrato.METODOS) == set(contrato.RESPUESTAS) - {"error"}
    assert validar_peticion("dia", {}) == []
    assert validar_peticion("serie", {"restaurante": "R901", "canal": "sala"}) == []
    assert validar_peticion("serie", {"restaurante": "R901"}) == ["canal: falta"]
    assert validar_peticion("historico", {"por_pagina": 1000})
    assert validar_peticion("copilot", {"pregunta": "¿Y en domicilio?", "historial": [{"rol": "persona", "texto": "Hola"}]}) == []
    assert validar_peticion("feedback", {"alerta_id": "R901-sala-20260930", "valor": "ruido"}) == []
    assert validar_peticion("feedback", {"alerta_id": "A00001", "valor": "ruido"})


def test_coherente_con_el_resto_del_codigo():
    no_son_alertas = {"sin_fila", "fuera_periodo"}                       # no pueden ser motivo de una alerta
    assert set(explicados.REGLAS.values()) - no_son_alertas <= set(contrato.COMPROBACIONES)
    assert set(contrato.COLUMNAS_ENTREGA.values()) <= set(contrato.ALERTA)
    assert list(contrato.COLUMNAS_ENTREGA)[:5] == ["restaurante_id", "canal", "fecha", "tipo", "score"]
    assert alerta_id("R901", "sala", "2026-09-30 00:00:00") == "R901-sala-20260930"


def test_el_documento_recoge_todos_los_campos():
    doc = (Path(__file__).parents[1] / "docs" / "CONTRATO.md").read_text(encoding="utf-8")
    formas = [contrato.ALERTA, contrato.RESTAURANTE, contrato.PUNTO, contrato.PUNTO_RED, contrato.LOCAL_RED, *contrato.RESPUESTAS.values(), *contrato.PETICIONES.values()]
    assert [k for f in formas for k in f if f"`{k}`" not in doc and f'"{k}"' not in doc] == []


# ------------------------------------------------------------------ comandos
@pytest.mark.parametrize("cmd", sorted(cli.DIFERIDOS))
def test_los_comandos_tienen_ayuda(cmd, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main([cmd, "--help"])
    assert e.value.code == 0 and cmd in capsys.readouterr().out


@pytest.mark.parametrize("cmd", sorted(cli.DIFERIDOS))
def test_un_modulo_que_falta_se_dice_claro(cmd, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_modulo", lambda nombre: None)
    assert cli.main([cmd]) == 1
    assert cli.DIFERIDOS[cmd][0] in capsys.readouterr().err


def test_un_modulo_nuevo_se_usa_sin_tocar_el_cli(monkeypatch):
    m = types.ModuleType("vigia.banco")
    m.argumentos = lambda p: p.add_argument("--rapido", action="store_true")
    m.comando = lambda cfg, a: 42 if a.rapido and a.semilla == 3 and cfg.datos.dir else 0
    monkeypatch.setitem(sys.modules, "vigia.banco", m)
    assert cli.main(["banco", "--semilla", "3", "--rapido"]) == 42


def test_un_fallo_dentro_del_modulo_no_se_esconde(monkeypatch):
    def falla(ruta):
        raise ModuleNotFoundError("No module named 'paquete_que_falta'", name="paquete_que_falta")
    monkeypatch.setattr(cli.importlib, "import_module", falla)
    with pytest.raises(ModuleNotFoundError):
        cli.main(["banco"])


def test_fecha_no_valida(capsys):
    with pytest.raises(SystemExit):
        cli.main(["hoy", "--fecha", "30/09/2026"])
    assert "AAAA-MM-DD" in capsys.readouterr().err
