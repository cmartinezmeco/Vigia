"""Explicación y recomendación de cada alerta diaria (issue 38).

Cada alerta lleva cuatro partes (qué pasó, cuánto, frente a qué y cuánto supone), una recomendación por canal
redactada como hipótesis y un detalle ampliado. Sin jerga, con cifras en formato español y las mismas cifras de
la alerta. Usa un conjunto pequeño inventado con el formato de los datos de RBE.
"""
import re

import numpy as np
import pandas as pd
import pytest

from vigia import explain, reto

FECHAS = pd.date_range("2024-01-01", "2024-12-31", freq="D")
CAIDA_SALA = ("R003", "sala", "2024-06-11")          # entran muchos menos clientes en sala
MEDIO = ("R007", "sala", "2024-07-09")               # mismos clientes, gastan mucho menos
DOMICILIO = ("R010", "domicilio", "2024-05-14")
AUTOKING = ("R002", "autoking", "2024-08-20")
SUBIDA = ("R005", "sala", "2024-09-10")
DOS_CANALES = ("R009", "2024-10-15")                 # caen la sala y el domicilio del mismo local

PROHIBIDAS = ["z-score", "zscore", "z robusto", "cusum", "outlier", "baseline", "residuo", "mad", "isolation",
              "xgboost", "clasificador", "modelo", "probabilidad", "score", "mediana", "percentil", "logarit",
              "umbral", "desviación típica", "nan", "none", "n/d"]


@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    d = tmp_path_factory.mktemp("rbe")
    rng = np.random.default_rng(7)
    provs = [("madrid", "comunidad-de-madrid"), ("barcelona", "cataluna"), ("valencia", "comunidad-valenciana")]
    rest, ventas = [], []
    for i in range(30):
        rid = f"R{i + 1:03d}"
        prov, ca = provs[i % 3]
        rest.append({"restaurante_id": rid, "marca": "Burger King", "pais": "España", "comunidad_autonoma": ca,
                     "provincia": prov, "tipologia": "fs", "tamano": "n", "ubicacion": "ordinal", "imagen": "prime",
                     "terraza": "si", "autoking": "si", "distancia_reparto": "m", "estado": "estandar",
                     "primera_venta": "2024-01-01", "ultima_venta": "2024-12-31"})
        nivel = rng.uniform(1500, 4000)
        canales = (("sala", 1.0), ("domicilio", 0.5), ("autoking", 0.7))
        for f in FECHAS:
            semana = 1.25 if f.day_of_week >= 4 else 1.0
            for canal, peso in canales:
                v = nivel * peso * semana * rng.lognormal(0, 0.05)
                ventas.append({"restaurante_id": rid, "fecha": f.strftime("%Y-%m-%d"), "canal": canal,
                               "ventas": v, "tickets": v / 12.0})
    v = pd.DataFrame(ventas)

    def escala(r, c, f, fv, fk):
        m = (v.restaurante_id == r) & (v.canal == c) & (v.fecha == f)
        v.loc[m, "ventas"] *= fv
        v.loc[m, "tickets"] *= fk

    escala(*CAIDA_SALA, 0.35, 0.35)
    escala(*MEDIO, 0.45, 1.0)
    escala(*DOMICILIO, 0.3, 0.3)
    escala(*AUTOKING, 0.3, 0.3)
    escala(*SUBIDA, 2.4, 2.4)
    for c in ("sala", "domicilio"):
        escala(DOS_CANALES[0], c, DOS_CANALES[1], 0.3, 0.3)
    v["ventas"] = v.ventas.round(2)
    v["tickets"] = v.tickets.round().clip(lower=1).astype(int)
    v["ticket_medio"] = (v.ventas / v.tickets).round(2)
    v.to_csv(d / "ventas_diarias.csv", index=False)
    pd.DataFrame(rest).to_csv(d / "restaurantes.csv", index=False)
    cal = [{"fecha": f.strftime("%Y-%m-%d"), "comunidad_autonoma": ca, "provincia": prov,
            "dia_semana": f.day_of_week + 1, "tipo_festivo": "", "laborable": int(f.day_of_week < 5),
            "vispera_festivo": 0, "post_festivo": 0, "puente": int(f.strftime("%Y-%m-%d") == SUBIDA[2]),
            "fin_de_semana_largo": "", "navidad": 0, "semana_santa": 0, "fecha_especial": "", "tipo_dia": "laborable",
            "periodo_especial": 0} for f in FECHAS for prov, ca in provs]
    pd.DataFrame(cal).to_csv(d / "calendario.csv", index=False)
    salida = tmp_path_factory.mktemp("salida")
    r = reto.ejecutar(d, salida, usar_modelo=False, verbose=False)
    return r["alertas"], salida


def _fila(a, rid, canal, fecha):
    f = a[(a.restaurante_id == rid) & (a.canal == canal) & (a.fecha == fecha)]
    assert len(f) == 1, (rid, canal, fecha)
    return f.iloc[0]


# ---------------------------------------------------------------- las cuatro partes y la recomendación
def test_todas_las_alertas_tienen_las_cuatro_partes(corrida):
    a, _ = corrida
    assert len(a) >= 6
    for f in a.itertuples():
        e = f.explicacion
        canal = explain.CANAL_DIARIO[f.canal]
        assert e.lower().startswith(canal)                                       # qué pasó: el canal…
        assert explain.DIAS["es"][pd.Timestamp(f.fecha).dayofweek] in e         # …y el día
        assert ("menos" if f.tipo == "caida" else "más") in e                   # en qué sentido
        assert explain.pct(abs(f.desviacion_pct), False) in e                   # cuánto
        assert f"frente a {explain.eur(f.ventas_esperadas)}" in e or explain.numero(f.tickets_esperados) in e
        assert explain.eur(f.impacto_estimado_eur) in e                         # cuánto supone
        assert f.recomendacion.startswith("Conviene")                           # qué revisar, como hipótesis
        assert len(f.detalle) > len(e)                                          # y un detalle ampliado


def test_recomendacion_concreta_por_canal(corrida):
    a, _ = corrida
    r = _fila(a, *DOMICILIO).recomendacion
    assert "plataformas" in r and "radio de reparto" in r and "tiempos" in r
    r = _fila(a, *AUTOKING).recomendacion
    assert "carril" in r and "caja" in r
    r = _fila(a, *CAIDA_SALA).recomendacion
    assert "abrió" in r and "aforo" in r and "personal" in r
    r = _fila(a, *SUBIDA).recomendacion
    assert "evento" in r and "Conviene comprobar si el puente" in r


def test_la_entrega_lleva_explicacion_recomendacion_y_detalle(corrida):
    _, salida = corrida
    f = pd.read_csv(salida / "anomalias.csv", dtype=str, keep_default_na=False)
    assert list(f.columns[:5]) == ["restaurante_id", "canal", "fecha", "tipo", "score"]
    assert {"explicacion", "recomendacion", "detalle"} <= set(f.columns)
    assert (f.explicacion != "").all() and (f.recomendacion != "").all() and (f.detalle != "").all()


# ---------------------------------------------------------------- sin jerga y con formato español
def test_sin_jerga_tecnica(corrida):
    a, _ = corrida
    texto = " ".join(a.explicacion.str.lower()) + " " + " ".join(a.recomendacion.str.lower()) + " " \
        + " ".join(a.detalle.str.lower())
    for palabra in PROHIBIDAS:
        assert not re.search(rf"\b{re.escape(palabra)}\b", texto), palabra


def test_cifras_en_formato_espanol_y_sin_recalcular(corrida):
    a, _ = corrida
    for f in a.itertuples():
        for t in (f.explicacion, f.detalle):
            assert not re.search(r"\d\.\d{1,2}(?!\d)", t), t                     # nada de 12.5: siempre 12,5
            assert not re.search(r"\d,\d{3}(?!\d)", t), t                        # ni 1,234: siempre 1.234
            assert "-" not in re.sub(r"[A-Za-zÁÉÍÓÚáéíóúñ]-[A-Za-z]", "", t)    # el signo menos es «−»
        # las cifras del texto son las de las columnas, solo con formato
        assert explain.eur(f.ventas) in f.detalle and explain.eur(f.impacto_estimado_eur) in f.detalle
    assert explain.numero(1234.5, 1) == "1.234,5" and explain.numero(-56789) == "−56.789"
    assert explain.pct(-12.5) == "−12,5 %" and explain.pct(-0.04) == "+0,0 %"
    assert explain.eur(-1234.4) == "−1.234 €"


# ---------------------------------------------------------------- el detalle ampliado
def test_detalle_distingue_tickets_y_ticket_medio(corrida):
    a, _ = corrida
    f = _fila(a, *MEDIO)
    assert f.palanca == "ticket_medio" and abs(f.tickets_pct) < 10
    assert "lo que cambia es el ticket medio" in f.detalle
    assert f.recomendacion.startswith(explain.REC_MEDIO["caida"])
    f = _fila(a, *CAIDA_SALA)
    assert f.palanca == "tickets" and "Viene del número de tickets" in f.detalle


def test_palanca_con_casi_ningun_ticket():
    """Si los tickets caen casi a cero, el ticket medio de ese día no dice nada: la palanca son los tickets."""
    from types import SimpleNamespace
    alerta = pd.DataFrame([{"restaurante_id": "R001", "canal": "sala", "fecha": "2024-01-08", "tipo": "caida",
                            "desviacion_pct": -99.4, "ventas": 39.0, "ventas_esperadas": 1886.0, "tickets": 1,
                            "tickets_esperados": 170.0, "impacto_estimado_eur": -1847.0}])
    D = SimpleNamespace(fechas=pd.DatetimeIndex(["2024-01-08"]), V=np.array([[39.0]]),
                        series=pd.DataFrame({"restaurante_id": ["R001"], "canal": ["sala"],
                                             "comunidad_autonoma": [None], "provincia": [None]}), cal={})
    res = SimpleNamespace(D=D, mercado_v=np.zeros((1, 1)), explicado=np.zeros((1, 1), bool),
                          esperado_v=np.array([[1886.0]]))
    f = reto.contexto_dia(res, alerta).iloc[0]
    assert f.palanca == "tickets" and f.ticket_medio_pct > 200
    d = explain.detalle_diario(f.to_dict())
    assert "Viene sobre todo del número de tickets (−99,4 %); el ticket medio también cambia" in d


def test_detalle_indica_otros_canales_del_local(corrida):
    a, _ = corrida
    sala, dom = _fila(a, DOS_CANALES[0], "sala", DOS_CANALES[1]), _fila(a, DOS_CANALES[0], "domicilio", DOS_CANALES[1])
    assert sala.otros_canales.startswith("domicilio (−") and dom.otros_canales.startswith("sala (−")
    assert "también hay alerta en otros canales del local: domicilio" in sala.detalle
    assert "lo común a todo el restaurante" in sala.recomendacion
    assert "Los demás canales del local no tienen alerta ese día." in _fila(a, *CAIDA_SALA).detalle


def test_detalle_cuenta_referencia_calendario_red_y_comparables(corrida):
    a, _ = corrida
    d = _fila(a, *CAIDA_SALA).detalle
    assert f"los martes de las {reto.SEMANAS} semanas anteriores" in d and "toda la cadena en sala" in d
    assert "No era festivo, víspera ni fecha especial en Valencia" in d
    assert "Ningún otro restaurante de Comunitat Valenciana" in d
    assert "restaurantes comparables de Comunitat Valenciana con sala" in d and "lo de este local es propio" in d
    s = _fila(a, *SUBIDA)
    assert s.calendario == "puente" and "Ojo: coincide con puente" in s.detalle


def test_breve_y_detalle_son_coherentes(corrida):
    a, _ = corrida
    for f in a.itertuples():
        # el detalle empieza contando lo mismo que la frase breve, con las mismas cifras
        cifra = explain.pct(abs(f.desviacion_pct), False)
        assert cifra in f.explicacion and cifra in f.detalle.split("\n")[0]


def test_sin_contexto_tambien_se_explica():
    """La entrega se puede escribir con solo las columnas del detector (sin contexto ni comparables)."""
    df = pd.DataFrame([{"restaurante_id": "R001", "canal": "autoking", "fecha": "2024-03-05", "tipo": "caida",
                        "score": 9.1, "metrica": "ventas", "desviacion_pct": -61.5, "ventas": 420.0,
                        "ventas_esperadas": 1090.4, "tickets": 40, "tickets_esperados": 95.0,
                        "impacto_estimado_eur": -670.4}])
    out = explain.anotar_diarias(df)
    f = out.iloc[0]
    assert f.explicacion == ("El autoking vendió un 61,5 % menos de lo esperado (420 € frente a 1.090 €) "
                             "el martes 5 mar 2024. Impacto estimado: −670 €.")
    assert f.recomendacion == explain.REC_CANAL[("caida", "autoking")]
    assert "No hay restaurantes comparables" in f.detalle
