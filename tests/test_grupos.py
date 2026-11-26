"""Patrones en varios locales (grupos.py) con datos inventados: identificadores R9xx que no existen en el reto."""
import pandas as pd

from vigia import grupos
from vigia.config import cargar_config

DIA = "2026-09-30"
CFG = cargar_config()


def _red(n=60):
    """60 locales: 12 en Galicia (lugo), el resto repartidos; todos con domicilio y sala activos."""
    filas = []
    for i in range(n):
        com, prov = ("galicia", "lugo") if i < 12 else (["madrid", "andalucia", "cataluna", "aragon"][i % 4], f"p{i % 8}")
        filas.append({"restaurante_id": f"R{900 + i}", "comunidad": com, "provincia": prov, "tipologia": "fs" if i % 2 else "il",
                      "tamano": "n", "ubicacion": "ordinal"})
    rest = pd.DataFrame(filas)
    activos = pd.DataFrame([{"restaurante_id": r, "canal": c} for r in rest.restaurante_id for c in ("sala", "domicilio")])
    return rest, activos


def _alerta(rid, canal="domicilio", fecha=DIA, tipo="caida", metrica="tickets", eur=-150.0, pct=-30.0):
    return {"restaurante_id": rid, "canal": canal, "fecha": fecha, "tipo": tipo, "metrica": metrica, "impacto_eur": eur,
            "desviacion_pct": pct, "alerta_id": f"{rid}-{canal}-{fecha.replace('-', '')}"}


def test_diez_caidas_pequenas_con_algo_en_comun_van_por_delante_de_una_mediana_aislada():
    rest, activos = _red()
    pequenas = [_alerta(f"R{900 + i}") for i in range(10)]                      # 10 locales de Galicia
    mediana = _alerta("R950", canal="sala", eur=-1200.0, pct=-45.0)
    al = pd.DataFrame(pequenas + [mediana])
    gs = grupos.agrupar(al, rest, activos, DIA, CFG)
    assert len(gs) == 1
    g = gs[0]
    assert g["locales"] == 10 and g["ambito_tipo"] == "provincia" and g["cuadrante"] == "pequeno_muchos"
    assert g["eur_conjunto"] == -1500.0
    orden = grupos.ranking(gs, al, CFG)
    assert [f["clase"] for f in orden] == ["grupo", "alerta"]
    assert orden[0]["puntos"] > orden[1]["puntos"]
    assert "posible origen común" in g["texto"] and "Domicilio cae en 10 locales de Lugo" in g["texto"]
    assert "hipótesis" in g["recomendacion"]


def test_alertas_sueltas_sin_nada_en_comun_no_forman_grupo():
    rest, activos = _red()
    # mismo día, pero canales, sentidos y motivos distintos y locales de sitios diferentes
    al = pd.DataFrame([_alerta("R913", "sala"), _alerta("R922", "domicilio", tipo="subida", eur=200, pct=50),
                       _alerta("R931", "domicilio", metrica="ventas"), _alerta("R944", "sala", tipo="subida", eur=300, pct=60)])
    assert grupos.agrupar(al, rest, activos, DIA, CFG) == []


def test_grupo_grande_no_destaca_si_es_lo_esperable_por_azar():
    rest, activos = _red()
    # dos mitades de 30 locales con la misma tasa de alertas: ninguna destaca frente a la otra
    mitad = ["madrid" if i < 30 else "andalucia" for i in range(60)]
    rest = rest.assign(comunidad=mitad, provincia=mitad, tipologia="fs")
    al = pd.DataFrame([_alerta(f"R{900 + i}") for i in range(0, 60, 2)])
    assert grupos.agrupar(al, rest, activos, DIA, CFG) == []


def test_ninguna_alerta_cuenta_dos_veces():
    rest, activos = _red()
    # 6 locales de Lugo que además son de la misma tipología: un solo grupo se queda con ellos
    al = pd.DataFrame([_alerta(f"R{900 + i}", eur=-100.0 * (i + 1)) for i in range(0, 12, 2)]
                      + [_alerta(f"R{900 + i}", fecha="2026-09-29") for i in range(0, 12, 2)])
    gs = grupos.agrupar(al, rest, activos, DIA, CFG)
    ids = [a for g in gs for a in g["alertas"]]
    assert len(ids) == len(set(ids))
    assert sum(g["eur_conjunto"] for g in gs) <= al.impacto_eur.abs().sum()
    g = gs[0]
    assert g["dias"] == 2 and g["locales"] == 6 and g["locales_hoy"] == 6
    assert g["eur_conjunto"] == al.impacto_eur.sum()
    assert round(sum(x["eur"] for x in g["por_local"]), 2) == g["eur_conjunto"]
    assert all(x["dias"] == 2 for x in g["por_local"])


def test_solo_datos_hasta_el_dia_simulado():
    rest, activos = _red()
    futuras = pd.DataFrame([_alerta(f"R{900 + i}", fecha="2026-10-01") for i in range(10)])
    assert grupos.agrupar(futuras, rest, activos, DIA, CFG) == []
    # un grupo de días pasados que ya no tiene alertas el día simulado no se enseña
    pasadas = pd.DataFrame([_alerta(f"R{900 + i}", fecha="2026-09-29") for i in range(10)])
    assert grupos.agrupar(pasadas, rest, activos, DIA, CFG) == []


def test_crece_si_hoy_hay_mas_locales_que_antes():
    rest, activos = _red()
    al = pd.DataFrame([_alerta(f"R{900 + i}", fecha="2026-09-29") for i in range(3)] + [_alerta(f"R{900 + i}") for i in range(8)])
    g = grupos.agrupar(al, rest, activos, DIA, CFG)[0]
    assert g["crece"] and g["locales"] == 8 and g["locales_hoy"] == 8


def test_binomial_cola():
    assert grupos.binomial_cola(0, 5, 0.5) == 1.0
    assert grupos.binomial_cola(3, 3, 0.5) == 0.125            # tres de tres en la mitad de la red: puro azar
    assert grupos.binomial_cola(10, 10, 0.2) < 1e-6           # diez de diez en el 20 % de la red: destaca
    assert grupos.binomial_cola(4, 3, 0.5) == 0.0


def test_tres_alertas_en_media_red_no_son_un_grupo():
    rest, activos = _red()
    mitad = ["madrid" if i < 30 else "andalucia" for i in range(60)]
    rest = rest.assign(comunidad=mitad, provincia=mitad, tipologia="fs")
    al = pd.DataFrame([_alerta("R900"), _alerta("R901"), _alerta("R902")])
    assert grupos.agrupar(al, rest, activos, DIA, CFG) == []
