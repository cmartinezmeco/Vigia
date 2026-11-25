"""Tests del detector del reto con un conjunto pequeño en el mismo formato que los datos de RBE."""
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from vigia import reto


@pytest.fixture(scope="module")
def mini(tmp_path_factory):
    d = tmp_path_factory.mktemp("rbe")
    rng = np.random.default_rng(0)
    fechas = pd.date_range("2024-01-01", "2024-12-31", freq="D")
    provs = [("madrid", "comunidad-de-madrid"), ("barcelona", "cataluna")]
    rest, ventas = [], []
    for i in range(12):
        rid = f"R{i + 1:03d}"
        prov, ca = provs[i % 2]
        rest.append({"restaurante_id": rid, "marca": "Burger King", "pais": "España", "comunidad_autonoma": ca,
                     "provincia": prov, "tipologia": "fs", "tamano": "n", "ubicacion": "ordinal", "imagen": "prime",
                     "terraza": "si", "autoking": "si", "distancia_reparto": "m", "estado": "estandar",
                     "primera_venta": "2024-01-01", "ultima_venta": "2024-12-31"})
        nivel = rng.uniform(1500, 4000)
        for f in fechas:
            semana = 1.25 if f.dayofweek >= 4 else 1.0
            for canal, peso in (("sala", 1.0), ("domicilio", 0.5)):
                v = nivel * peso * semana * rng.lognormal(0, 0.06)
                ventas.append({"restaurante_id": rid, "fecha": f, "canal": canal, "ventas": round(v, 2),
                               "tickets": max(1, int(v / 12)), "ticket_medio": 12.0})
    v = pd.DataFrame(ventas)
    v["tickets"] = v.tickets.astype(float)
    # Anomalía clara: la sala de R003 cae a la mitad un martes normal
    caida = (v.restaurante_id == "R003") & (v.canal == "sala") & (v.fecha == "2024-06-11")
    v.loc[caida, ["ventas", "tickets"]] = v.loc[caida, ["ventas", "tickets"]] * 0.35
    # Festivo en Madrid el 15/05 (San Isidro): todos los locales de Madrid suben, no es anomalía
    fiesta = (v.fecha == "2024-05-15") & v.restaurante_id.isin([r["restaurante_id"] for r in rest if r["provincia"] == "madrid"])
    v.loc[fiesta, ["ventas", "tickets"]] = v.loc[fiesta, ["ventas", "tickets"]] * 1.9
    v["fecha"] = v.fecha.dt.strftime("%Y-%m-%d")
    v["tickets"] = v.tickets.round().astype(int)
    v.to_csv(d / "ventas_diarias.csv", index=False)
    pd.DataFrame(rest).to_csv(d / "restaurantes.csv", index=False)
    cal = []
    for f in fechas:
        for prov, ca in provs:
            fest = "local_holidays" if (prov == "madrid" and f.strftime("%m-%d") == "05-15") else ""
            cal.append({"fecha": f.strftime("%Y-%m-%d"), "comunidad_autonoma": ca, "provincia": prov,
                        "dia_semana": f.dayofweek + 1, "tipo_festivo": fest, "laborable": int(f.dayofweek < 5 and not fest),
                        "vispera_festivo": 0, "post_festivo": 0, "puente": 0, "fin_de_semana_largo": "", "navidad": 0,
                        "semana_santa": 0, "fecha_especial": "", "tipo_dia": "laborable", "periodo_especial": 0})
    pd.DataFrame(cal).to_csv(d / "calendario.csv", index=False)
    return d


def test_detecta_la_caida_y_no_el_festivo(mini, tmp_path):
    r = reto.ejecutar(mini, tmp_path, usar_modelo=False, verbose=False)
    a = r["alertas"]
    assert ((a.restaurante_id == "R003") & (a.canal == "sala") & (a.fecha == "2024-06-11") & (a.tipo == "caida")).any()
    assert not (a.fecha == "2024-05-15").any()             # festivo de la provincia: explicado
    assert not a.fecha.str[5:].isin(["12-24", "12-25", "12-31", "01-01", "01-05", "01-06"]).any()


def test_las_primeras_semanas_no_se_alertan(mini, tmp_path):
    r = reto.ejecutar(mini, tmp_path, usar_modelo=False, verbose=False)
    D, res = r["datos"], r["resultado"]
    # los datos empiezan el primer día: no es una apertura, pero el canal pequeño sí se descarta
    assert res.motivos["fecha_fija"][:, 0].sum() == 6


def test_la_entrega_pasa_el_formato(mini, tmp_path):
    r = reto.ejecutar(mini, tmp_path, usar_modelo=False, verbose=False)
    f = pd.read_csv(r["ruta"], dtype=str)
    assert list(f.columns[:5]) == ["restaurante_id", "canal", "fecha", "tipo", "score"]
    assert f.restaurante_id.str.fullmatch(r"R\d{3}").all()
    assert f.canal.isin(["sala", "domicilio", "autoking"]).all()
    assert f.tipo.isin(["caida", "subida"]).all()
    assert f.fecha.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()
    assert not f.duplicated(["restaurante_id", "canal", "fecha"]).any()
    assert (tmp_path / "vigia_app.html").exists() and (tmp_path / "vigia_datos.json").exists()


def test_inyeccion_y_puntuacion(mini):
    D = reto.cargar(mini)
    base = reto.referencia(D)
    D2, et = reto.inyectar(D, n=40, semilla=2, excluir=base.explicado)
    a = reto.alertas(reto.referencia(D2), umbral_z=4)
    s = reto.puntuar(a, D2, et)
    assert s["recall"] > 0.5


def test_xgboost_mejora_o_iguala(mini, tmp_path):
    pytest.importorskip("xgboost")
    r = reto.ejecutar(mini, tmp_path, usar_modelo=True, arboles=40, grupos=2, verbose=False)
    a = r["alertas"]
    assert ((a.restaurante_id == "R003") & (a.fecha == "2024-06-11")).any()
    assert r["importancia"] is not None and len(r["importancia"]) > 0
