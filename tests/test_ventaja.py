"""Cuánto antes avisa Vigía que una revisión semanal (ventaja.py), con datos inventados."""
import numpy as np
import pandas as pd
import pytest

from vigia import tipos, ventaja
from vigia.config import cargar_config

from test_tipos import INICIO, T_ESCALON, _panel


def test_semanas_cierran_en_domingo_y_miden_la_desviacion():
    fechas = pd.date_range("2025-01-06", periods=28)        # lunes
    V = np.full((28, 1), 100.0)
    V[14:21] = 80.0                                          # la tercera semana, un 20 % menos
    E = np.full_like(V, 100.0)
    fin, dev = ventaja.semanas(V, E, fechas)
    assert (fechas[fin].dayofweek == 6).all() and len(fin) == 4
    assert np.allclose(dev[:, 0], [0, 0, -0.2, 0])
    # con menos de 4 días comparables, la semana no se evalúa
    V[0:5] = np.nan
    _, dev = ventaja.semanas(V, E, fechas)
    assert np.isnan(dev[0, 0])


def test_el_aviso_semanal_salta_en_la_semana_que_completa_la_racha():
    dev = np.array([[0.0], [-0.12], [-0.15], [-0.2], [0.0], [0.12], [0.11]])
    av = ventaja.avisos_semanales(dev, 0.10, 2)
    assert av[:, 0].tolist() == [0, 0, -1, 0, 0, 0, 1]      # una vez por racha, en la segunda semana
    assert ventaja.avisos_semanales(dev, 0.10, 1)[:, 0].tolist() == [0, -1, 0, 0, 0, 1, 0]


@pytest.fixture(scope="module")
def cfg():
    return cargar_config("config/rbe.yaml", explicados={"periodo_inicio": None})


def test_ventaja_en_un_escalon(cfg):
    panel = _panel(escalon=True)
    tabla = tipos.calcular(cfg, panel=panel)
    _, aj, _ = tipos.ajuste(cfg, panel)
    corr, esp = tipos.sin_estacionalidad(aj, cfg.tipos)
    r = ventaja.en_datos(tabla, panel, esp, corr, 0.10, 2)["cambio_nivel"]
    assert r["cambios"] >= 1 and r["comparados"] >= 1
    # Vigía y la revisión semanal avisan en las semanas siguientes al escalón
    x = tabla[(tabla.restaurante_id == "R007") & (tabla.tipo_alerta == "cambio_nivel")].iloc[0]
    aviso = (pd.Timestamp(x.fecha_aviso) - (INICIO + pd.Timedelta(days=T_ESCALON))).days
    assert abs(r["dias_ventaja_mediana"]) <= 21 and 0 <= aviso <= 28
    # una revisión semanal más exigente da menos avisos en los datos sin cambios
    assert ventaja.ruido_semanal(panel, corr, esp, 0.30, 2) <= ventaja.ruido_semanal(panel, corr, esp, 0.10, 1)
