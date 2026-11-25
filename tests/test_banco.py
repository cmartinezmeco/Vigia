"""Banco de pruebas y métricas del reto (issue 32)."""
import argparse

import numpy as np
import pandas as pd
import pytest

from vigia import banco, reto
from vigia.evaluate import metricas_reto


# ---------------------------------------------------------------- métricas del enunciado
def _clave(n=10):
    return pd.DataFrame({"restaurante_id": [f"R{i:03d}" for i in range(n)], "canal": "sala", "fecha": "2024-01-10",
                         "tipo": "caida"})


def test_reproduce_el_ejemplo_del_enunciado():
    clave = _clave()
    alertas = pd.concat([clave.head(5),                                        # 5 aciertos con el tipo
                         clave.iloc[[5]].assign(tipo="subida"),                # 1 día correcto, tipo al revés
                         pd.DataFrame({"restaurante_id": ["R100", "R101"], "canal": "sala", "fecha": "2024-01-10",
                                       "tipo": "caida"})])                     # 2 días normales
    m = metricas_reto(alertas, clave)
    assert round(m["precision"], 3) == 0.625 and round(m["recall"], 3) == 0.500
    assert round(m["f1"], 3) == 0.556 and round(m["f1_deteccion"], 3) == 0.667
    assert round(m["precision_100"], 3) == 0.050


def test_precision_100_divide_siempre_entre_100_y_desempata_por_orden():
    clave = _clave(3)
    pocas = clave.assign(score=1.0)
    assert metricas_reto(pocas, clave)["precision_100"] == 0.03
    # 101 alertas con el mismo score: la que acierta va la última y se queda fuera del top 100
    relleno = pd.DataFrame({"restaurante_id": [f"X{i}" for i in range(100)], "canal": "sala", "fecha": "2024-01-10",
                            "tipo": "caida", "score": 1.0})
    m = metricas_reto(pd.concat([relleno, clave.head(1).assign(score=1.0)]), clave)
    assert m["precision_100"] == 0.0


def test_recall_por_impacto_y_dias_neutros():
    clave = _clave(2).assign(impacto_eur=[-900.0, -100.0])
    m = metricas_reto(clave.head(1), clave)
    assert m["recall_impacto"] == pytest.approx(0.9)
    falsa = pd.DataFrame({"restaurante_id": ["R050"], "canal": "sala", "fecha": "2024-01-10", "tipo": "caida"})
    m = metricas_reto(pd.concat([clave, falsa]), clave, neutros=falsa)
    assert m["precision"] == 1.0                    # la alerta en un día neutro ni suma ni resta


# ---------------------------------------------------------------- banco con un conjunto pequeño inventado
@pytest.fixture(scope="module")
def datos(tmp_path_factory):
    d = tmp_path_factory.mktemp("rbe")
    rng = np.random.default_rng(3)
    fechas = pd.date_range("2024-01-01", "2024-12-31", freq="D")
    provs = [("madrid", "comunidad-de-madrid"), ("sevilla", "andalucia")]
    rest, ventas = [], []
    for i in range(20):
        rid = f"R{i + 1:03d}"
        prov, ca = provs[i % 2]
        rest.append({"restaurante_id": rid, "marca": "Burger King", "pais": "España", "comunidad_autonoma": ca,
                     "provincia": prov, "tipologia": "fs", "tamano": "n", "ubicacion": "ordinal", "imagen": "prime",
                     "terraza": "si", "autoking": "si", "distancia_reparto": "m", "estado": "estandar",
                     "primera_venta": "2024-01-01", "ultima_venta": "2024-12-31"})
        nivel = rng.uniform(1500, 4000)
        for f in fechas:
            semana = 1.25 if f.day_of_week >= 4 else 1.0
            for canal, peso in (("sala", 1.0), ("domicilio", 0.5 if i % 4 else 0.04)):   # algunos domicilios mínimos
                v = nivel * peso * semana * rng.lognormal(0, 0.06)
                ventas.append({"restaurante_id": rid, "fecha": f.strftime("%Y-%m-%d"), "canal": canal,
                               "ventas": round(v, 2), "tickets": max(1, int(v / 12)), "ticket_medio": 12.0})
    pd.DataFrame(ventas).to_csv(d / "ventas_diarias.csv", index=False)
    pd.DataFrame(rest).to_csv(d / "restaurantes.csv", index=False)
    festivos = {"03-19", "05-02", "08-15", "10-12", "11-01"}
    cal = [{"fecha": f.strftime("%Y-%m-%d"), "comunidad_autonoma": ca, "provincia": prov, "dia_semana": f.day_of_week + 1,
            "tipo_festivo": "regional_holidays" if f.strftime("%m-%d") in festivos else "",
            "laborable": int(f.day_of_week < 5), "vispera_festivo": 0, "post_festivo": 0, "puente": 0,
            "fin_de_semana_largo": "", "navidad": 0, "semana_santa": 0, "fecha_especial": "", "tipo_dia": "laborable",
            "periodo_especial": 0} for f in fechas for prov, ca in provs]
    pd.DataFrame(cal).to_csv(d / "calendario.csv", index=False)
    return reto.cargar(d)


def test_misma_semilla_mismo_resultado(datos):
    r1, r2 = banco.medir(datos, semilla=5, n=60), banco.medir(datos, semilla=5, n=60)
    assert r1["detectores"] == r2["detectores"] and r1["trampas"] == r2["trampas"]
    pd.testing.assert_frame_equal(r1["por_grupo"], r2["por_grupo"])
    r3 = banco.medir(datos, semilla=6, n=60)
    assert r3["detectores"] != r1["detectores"]


def test_inyecta_anomalias_variadas_y_trampas(datos):
    base = reto.referencia_historica(datos)
    D2, clave, trampas = banco.inyectar(datos, base, semilla=1, n=80)
    assert len(clave) >= 80 and set(clave.tipo) == {"caida", "subida"}
    assert set(clave.metrica) == set(banco.METRICAS) and set(clave.tamano) == set(banco.TAMANOS)
    assert clave.duracion.between(1, 4).all() and not clave.duplicated(["t", "j"]).any()
    assert {"comunidad", "festivo", "canal_pequeno", "deriva_lenta"} <= set(trampas.trampa)
    assert not set(zip(clave.t, clave.j)) & set(zip(trampas.t, trampas.j))      # no se pisan
    assert not np.array_equal(D2.V, datos.V, equal_nan=True) and np.isnan(D2.V).sum() == np.isnan(datos.V).sum()


def test_resultado_por_canal_tamano_y_tipo(datos):
    r = banco.medir(datos, semilla=2, n=60)
    g = r["por_grupo"]
    assert {"canal", "tamano", "tipo", "metrica", "duracion"} <= set(g.grupo)
    v = r["detectores"]["vigia"]
    assert {"f1", "f1_deteccion", "precision_100", "recall_impacto", "precision_sin_base",
            "trampas_con_alerta"} <= set(v)
    # festivos y canales pequeños están explicados: el detector no puede alertarlos
    assert v["trampas_con_alerta"]["festivo"]["alertas"] == 0
    assert v["trampas_con_alerta"]["canal_pequeno"]["alertas"] == 0
    assert "Recall por grupo" in banco.resumen(r)


def test_comando_escribe_los_resultados(datos, tmp_path, monkeypatch):
    monkeypatch.setattr(banco.reto, "cargar", lambda *a, **k: datos)
    a = argparse.Namespace(semilla=4, datos="x", anomalias=40, salida=str(tmp_path))
    assert banco.comando(None, a) == 0
    assert (tmp_path / "banco.json").exists() and (tmp_path / "banco_por_grupo.csv").exists()
