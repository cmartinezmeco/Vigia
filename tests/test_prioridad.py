import pandas as pd
import pytest

from vigia.prioritize import priorizar_diarias


def _alerta(fecha, canal="sala", tipo="subida", restaurante="local"):
    return {
        "restaurante_id": restaurante, "canal": canal, "fecha": fecha, "tipo": tipo,
        "ventas": 1700, "ventas_esperadas": 1800, "z_ventas": -1, "z_tickets": 7, "score": 0.97,
    }


def test_urgencia_diaria_combina_racha_canales_y_repeticiones():
    datos = pd.DataFrame([
        _alerta("2026-08-01"),
        _alerta("2026-08-23"),
        _alerta("2026-08-25"),
        _alerta("2026-08-26"),
        _alerta("2026-08-26", canal="domicilio", tipo="caida"),
        _alerta("2026-08-26", canal="autoking", restaurante="otro"),
        _alerta("2026-09-30"),
    ])
    alertas = priorizar_diarias(datos)
    assert alertas.racha_dias.tolist() == [1, 1, 1, 2, 1, 1, 1]
    assert alertas.canales_dia.tolist() == [1, 1, 1, 2, 2, 1, 1]
    assert alertas.repeticiones_recientes.tolist() == [0, 1, 2, 2, 0, 0, 0]
    assert alertas.loc[3, "urgencia"] == "Alta"
    assert alertas.loc[3, "prioridad_puntos"] > alertas.loc[2, "prioridad_puntos"]
    assert alertas.loc[3, "comp_urgencia"] == pytest.approx((2 / 3 + 1 / 2 + 1) / 3)
    pd.testing.assert_series_equal(alertas.score, datos.score)


def test_impacto_conserva_signo_y_prioridad_no_usa_probabilidad_como_rareza():
    alerta = priorizar_diarias(pd.DataFrame([_alerta("2026-06-15")])).iloc[0]
    assert alerta.tipo == "subida"
    assert alerta.impacto_eur == -100
    assert alerta.comp_rareza == 7 / 8
    assert 0 <= alerta.prioridad_puntos <= 100
