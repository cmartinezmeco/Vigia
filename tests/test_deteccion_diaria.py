"""Detección por día (issue 31): una alerta por restaurante, canal y día, nunca en días no evaluables, con el
contexto «ya venía bajando o subiendo» y los días compartidos como aviso de red.

Usa un conjunto pequeño inventado con el formato de los datos de RBE.
"""
import numpy as np
import pandas as pd
import pytest

from vigia import explicados as E
from vigia import reto

FECHAS = pd.date_range("2024-01-01", "2024-12-31", freq="D")
CAIDA = "2024-06-11"                  # la sala de R003 cae a un tercio un martes normal
EVENTO = "2024-09-17"                 # todos los locales de Madrid caen a la vez: evento general
APERTURA = pd.Timestamp("2024-04-01")  # R012 abre este día…
EN_APERTURA = "2024-04-16"            # …y a las dos semanas tiene un día rarísimo (no se alerta)
BAJADA = pd.Timestamp("2024-10-01")   # la sala de R005 baja un 30 % de forma sostenida…
EN_BAJADA = "2024-10-22"              # …y tres semanas después tiene una caída fuerte


@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    d = tmp_path_factory.mktemp("rbe")
    rng = np.random.default_rng(1)
    provs = [("madrid", "comunidad-de-madrid"), ("barcelona", "cataluna"), ("valencia", "comunidad-valenciana")]
    rest, ventas = [], []
    for i in range(30):
        rid = f"R{i + 1:03d}"
        prov, ca = provs[i % 3]
        abre = APERTURA if rid == "R012" else FECHAS[0]
        rest.append({"restaurante_id": rid, "marca": "Burger King", "pais": "España", "comunidad_autonoma": ca,
                     "provincia": prov, "tipologia": "fs", "tamano": "n", "ubicacion": "ordinal", "imagen": "prime",
                     "terraza": "si", "autoking": "si", "distancia_reparto": "m", "estado": "estandar",
                     "primera_venta": abre.strftime("%Y-%m-%d"), "ultima_venta": "2024-12-31"})
        nivel = rng.uniform(1500, 4000)
        for f in FECHAS:
            if f < abre:
                continue
            semana = 1.25 if f.day_of_week >= 4 else 1.0
            for canal, peso in (("sala", 1.0), ("domicilio", 0.5)):
                v = nivel * peso * semana * rng.lognormal(0, 0.06)
                ventas.append({"restaurante_id": rid, "fecha": f, "canal": canal, "ventas": round(v, 2),
                               "tickets": max(1, int(v / 12)), "ticket_medio": 12.0})
    v = pd.DataFrame(ventas)
    v["tickets"] = v.tickets.astype(float)

    def escala(mask, f):
        v.loc[mask, ["ventas", "tickets"]] = v.loc[mask, ["ventas", "tickets"]] * f

    escala((v.restaurante_id == "R003") & (v.canal == "sala") & (v.fecha == CAIDA), 0.35)
    madrid = [x["restaurante_id"] for x in rest if x["provincia"] == "madrid"]
    escala((v.fecha == EVENTO) & v.restaurante_id.isin(madrid), 0.35)
    escala((v.restaurante_id == "R012") & (v.canal == "sala") & (v.fecha == EN_APERTURA), 0.2)
    escala((v.restaurante_id == "R005") & (v.canal == "sala") & (v.fecha >= BAJADA), 0.7)
    escala((v.restaurante_id == "R005") & (v.canal == "sala") & (v.fecha == EN_BAJADA), 0.35)
    v["fecha"] = v.fecha.dt.strftime("%Y-%m-%d")
    v["tickets"] = v.tickets.round().astype(int)
    v.to_csv(d / "ventas_diarias.csv", index=False)
    pd.DataFrame(rest).to_csv(d / "restaurantes.csv", index=False)
    cal = [{"fecha": f.strftime("%Y-%m-%d"), "comunidad_autonoma": ca, "provincia": prov,
            "dia_semana": f.day_of_week + 1, "tipo_festivo": "", "laborable": int(f.day_of_week < 5),
            "vispera_festivo": 0, "post_festivo": 0, "puente": 0, "fin_de_semana_largo": "", "navidad": 0,
            "semana_santa": 0, "fecha_especial": "", "tipo_dia": "laborable", "periodo_especial": 0}
           for f in FECHAS for prov, ca in provs]
    pd.DataFrame(cal).to_csv(d / "calendario.csv", index=False)
    salida = tmp_path_factory.mktemp("salida")
    return reto.ejecutar(d, salida, usar_modelo=False, verbose=False), salida


def test_una_fila_por_restaurante_canal_y_dia_sin_total(corrida):
    r, _ = corrida
    a = r["alertas"]
    assert len(a) and not a.duplicated(["restaurante_id", "canal", "fecha"]).any()
    assert set(a.canal) <= {"sala", "domicilio", "autoking"}
    assert set(a.tipo) <= {"caida", "subida"}
    assert ((a.restaurante_id == "R003") & (a.canal == "sala") & (a.fecha == CAIDA) & (a.tipo == "caida")).any()


def test_ninguna_alerta_en_dias_no_evaluables(corrida):
    r, _ = corrida
    D, res, a = r["datos"], r["resultado"], r["alertas"]
    ex = E.marcar(D.panel, D.cfg, con_esperado=False)
    pos_t = {f: i for i, f in enumerate(D.fechas.strftime("%Y-%m-%d"))}
    pos_j = {(x, c): j for j, (x, c) in enumerate(zip(D.series.restaurante_id, D.series.canal))}
    t = a.fecha.map(pos_t).to_numpy()
    j = np.array([pos_j[(x, c)] for x, c in zip(a.restaurante_id, a.canal)])
    assert (ex.codigo[:, D.cols][t, j] == E.EVALUABLE).all()           # reglas comunes de explicados.py
    assert not res.explicado[t, j].any()                               # y canal pequeño del detector
    # la apertura de R012 tapa su día rarísimo de la segunda semana
    assert not ((a.restaurante_id == "R012") & (a.fecha == EN_APERTURA)).any()
    assert D.series.loc[D.series.restaurante_id == "R012", "primera_venta"].eq(APERTURA).all()


def test_un_dia_compartido_es_aviso_de_red_y_no_alerta(corrida):
    r, salida = corrida
    a, avisos = r["alertas"], r["resultado"].avisos_red
    assert not (a.fecha == EVENTO).any()
    fila = avisos[avisos.fecha == EVENTO]
    assert len(fila) >= 1 and (fila.sentido == "caen").all() and fila.locales.iloc[0] >= 8
    assert fila.aviso.iloc[0].startswith("Día compartido")
    assert (salida / "avisos_red.csv").exists()


def test_contexto_ya_venia_bajando(corrida):
    r, _ = corrida
    a = r["alertas"]
    fila = a[(a.restaurante_id == "R005") & (a.canal == "sala") & (a.fecha == EN_BAJADA)]
    assert len(fila) == 1 and fila.contexto.iloc[0].startswith("Ya venía bajando")
    assert fila.tendencia_previa_pct.iloc[0] < -10
    normal = a[(a.restaurante_id == "R003") & (a.fecha == CAIDA)]
    assert normal.contexto.iloc[0] == ""


def test_la_entrega_solo_lleva_el_periodo_del_reto(corrida):
    r, salida = corrida
    f = pd.read_csv(salida / "anomalias.csv", dtype=str)
    assert list(f.columns[:5]) == ["restaurante_id", "canal", "fecha", "tipo", "score"]
    assert {"contexto", "tendencia_previa_pct"} <= set(f.columns)
    assert f.fecha.between("2023-08-05", "2026-09-30").all()


def test_el_html_sin_servidor_lleva_la_red_del_ultimo_dia(corrida):
    """La vista Hoy abierta como fichero usa lo mismo que /api/red, calculado para el último día."""
    import json

    from vigia import contrato
    _, salida = corrida
    red = json.loads((salida / "vigia_datos.json").read_text(encoding="utf-8"))["red"]
    assert contrato.validar_respuesta("red", red) == []
    assert red["dia_simulado"] == "2024-12-31" and len(red["puntos"]) == 90
    assert {l["restaurante_id"] for l in red["locales"]} <= {f"R{i:03d}" for i in range(1, 31)}
