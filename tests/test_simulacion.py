from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest

from vigia import contrato, simulacion
from vigia.config import cargar_config
from vigia.io import FLAGS, Panel


def _panel():
    n, locales = 160, 6
    fechas = pd.date_range("2025-01-01", periods=n)
    series = pd.DataFrame({
        "restaurante_id": [f"R{i:03d}" for i in range(1, locales + 1)], "canal": "sala",
        "pais": "España", "zona": "Norte", "marca": "Burger King",
        "fecha_cierre": [pd.NaT, fechas[120], pd.NaT, pd.NaT, pd.NaT, pd.NaT],
    })
    ventas = np.full((n, locales), 2000.0)
    tickets = np.full_like(ventas, 150)
    ventas[[110, 119, 120], 0] = 700
    tickets[[110, 119, 120], 0] = 60
    ventas[121:132, 0] = tickets[121:132, 0] = np.nan
    ventas[121:, 1] = tickets[121:, 1] = np.nan
    flags = {flag: np.zeros_like(ventas) for flag in FLAGS}
    return Panel(fechas, series, ventas, tickets, flags)


def _recortar(panel, dias):
    return replace(panel, fechas=panel.fechas[:dias], V=panel.V[:dias], K=panel.K[:dias],
                   flags={k: v[:dias] for k, v in panel.flags.items()})


def test_historico_coincide_con_ejecutar_con_los_datos_recortados():
    panel = _panel()
    cfg = cargar_config("config/rbe.yaml")
    recortado = _recortar(panel, 121)
    fecha = recortado.fechas[-1].date().isoformat()
    completo = simulacion.calcular(panel, cfg)
    corto = simulacion.calcular(recortado, cfg)
    for tabla in ("alertas", "series", "dias", "avisos_red"):
        pasado = completo[tabla].loc[completo[tabla].fecha <= fecha].reset_index(drop=True)
        pd.testing.assert_frame_equal(pasado, corto[tabla].reset_index(drop=True))
    assert corto["alertas"].estado.tolist() == ["nueva", "repetida", "continua"]
    assert corto["alertas"].fecha.iloc[-1] == fecha
    reabre = panel.fechas[132].date().isoformat()
    puntos = completo["series"].query("restaurante_id == 'R001' and fecha == @reabre")
    assert puntos.motivo_exclusion.str.contains("cierre del restaurante").all()


def test_lectura_para_la_api_y_para_un_dia_sin_alertas(tmp_path):
    pytest.importorskip("pyarrow")
    cfg = cargar_config("config/rbe.yaml")
    panel = _panel()
    tablas = simulacion.calcular(panel, cfg)
    simulacion.guardar(tablas, tmp_path, {"version": 1})
    dia = panel.fechas[120].date().isoformat()
    consulta = simulacion.leer_dia(tmp_path, dia)
    assert consulta["dia_simulado"] == dia
    assert consulta["resumen"]["restaurantes_revisados"] == 6
    assert consulta["resumen"]["alertas"] == 1
    assert contrato.validar_respuesta("dia", consulta, dia) == []
    assert simulacion.leer_dia(tmp_path)["dia_simulado"] == panel.fechas[-1].date().isoformat()
    assert simulacion.leer_dia(tmp_path, "2025-01-01")["alertas"] == []
    with pytest.raises(ValueError, match="entre"):
        simulacion.leer_dia(tmp_path, "2027-01-01")


def test_parquet_sin_alertas_tambien_se_puede_consultar(tmp_path):
    pytest.importorskip("pyarrow")
    cfg = cargar_config("config/rbe.yaml")
    tablas = simulacion.calcular(_recortar(_panel(), 100), cfg)
    assert tablas["alertas"].empty
    simulacion.guardar(tablas, tmp_path, {"version": 1})
    assert simulacion.leer_dia(tmp_path)["alertas"] == []
