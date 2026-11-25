import numpy as np
import pandas as pd

from vigia import baseline, explicados
from vigia.config import cargar_config
from vigia.io import FLAGS, Panel


def _panel(dias=210, series=8):
    fechas = pd.date_range("2025-01-01", periods=dias)
    metadata = pd.DataFrame({"restaurante_id": [f"local-{i}" for i in range(series)],
                             "pais": "España", "canal": "sala", "zona": "norte",
                             "tipologia": "calle"}, index=range(series))
    flags = {f: np.zeros((dias, series)) for f in FLAGS}
    flags["festivo"][10::19] = 1
    flags["no_lectivo"][9::19] = 1
    semanal = (1 + 0.05 * fechas.day_of_week.to_numpy())[:, None]
    locales = np.linspace(1, 1.3, series)
    ventas = 1000 * semanal * locales * np.where(flags["festivo"], 0.75, 1)
    tickets = 100 * semanal * locales * np.where(flags["festivo"], 1.3, 1)
    ventas[144, 0] = tickets[144, 0] = np.nan
    return Panel(fechas, metadata, ventas, tickets, flags)


def _recortar(panel, dias, series):
    return Panel(panel.fechas[:dias], panel.series.iloc[:series],
                 panel.V[:dias, :series], panel.K[:dias, :series],
                 {f: a[:dias, :series] for f, a in panel.flags.items()})


def test_patron_diario_no_cambia_al_anadir_futuro():
    cfg = cargar_config("config/rbe.yaml", baseline={"segmentos_comparables": ["zona"]})
    panel = _panel()
    panel.V[:170, -1] = panel.K[:170, -1] = np.nan
    panel.V[170:] *= 1.4
    panel.K[170:] *= 0.65
    pasado = _recortar(panel, 170, 7)
    for metrica in ("V", "K"):
        completo = baseline.ajustar_metrica(getattr(panel, metrica), panel, cfg)
        corto = baseline.ajustar_metrica(getattr(pasado, metrica), pasado, cfg)
        for campo in ("esp_rapido", "esp_lento", "z_rapido", "s_rapido", "efecto_cal", "m_rapido"):
            np.testing.assert_allclose(getattr(completo, campo)[:170, :7], getattr(corto, campo), atol=1e-9)


def test_el_calendario_aprende_por_metrica_y_se_congela_en_el_corte():
    cfg = cargar_config("config/rbe.yaml")
    panel = _panel()
    corte = panel.fechas[155]
    dia_festivo = 181
    panel.V[155:] *= 1.2
    panel.K[155:] *= 0.8
    for metrica, signo in (("V", -1), ("K", 1)):
        ajuste = baseline.ajustar_metrica(getattr(panel, metrica), panel, cfg, str(corte.date()))
        assert signo * ajuste.efecto_cal[dia_festivo, 0] > 0.15
        assert ajuste.efecto_cal[162, 0] == ajuste.efecto_cal[dia_festivo, 0]
        assert np.isnan(ajuste.z_rapido[144, 0])


def test_vispera_y_hueco_no_entran_en_la_mediana():
    cfg = cargar_config("config/rbe.yaml", baseline={"ajuste_comparables": False})
    panel = _panel()
    panel.flags["no_lectivo"][133, 0] = 1
    panel.V[133, 0] = 9000
    panel.V[140, 0] = np.nan
    cfg.baseline.lags_rapido = [7, 14, 21]
    cfg.baseline.min_obs_rapido = 1
    ajuste = baseline.ajustar_metrica(panel.V, panel, cfg)
    assert np.isclose(ajuste.esp_rapido[147, 0], panel.V[126, 0])


def test_comparables_sin_suficientes_datos_vuelven_al_grupo_nacional():
    panel = _panel()
    panel.series.loc[4:, "zona"] = "sur"
    cfg = cargar_config("config/rbe.yaml", baseline={"grupo_comparables_min": 4})
    desvio = np.broadcast_to([0.2] * 4 + [-0.2] * 4, (10, 8)).copy()
    desvio[-1, 0] = np.nan
    (nacional, bruto, _), _ = baseline._comparables_diarios(desvio, panel.series, cfg.baseline)
    cfg.baseline.segmentos_comparables = ["zona"]
    (local, bruto_local, _), _ = baseline._comparables_diarios(desvio, panel.series, cfg.baseline)
    assert local[-2, 1] > nacional[-2, 1]
    assert local[-1, 1] == nacional[-1, 1]
    np.testing.assert_array_equal(bruto_local, bruto)


def test_fecha_fija_sin_indicador_no_alimenta_el_patron():
    cfg = cargar_config("config/rbe.yaml", baseline={"lags_rapido": [21], "min_obs_rapido": 1})
    panel = _panel()
    ajuste = baseline.ajustar_metrica(panel.V, panel, cfg)
    assert panel.fechas[5] == pd.Timestamp("2025-01-06")
    assert not panel.flags["festivo"][5].any()
    assert np.isnan(ajuste.esp_rapido[26]).all()


def test_exclusiones_usan_ventas_antes_de_comparables_y_minimo_de_tickets():
    cfg = cargar_config("config/rbe.yaml", explicados={"compartido_min_restaurantes": 5})
    panel = _panel()
    panel.K[:, 0] *= 0.1
    panel.V[150] *= 0.5
    ventas = baseline.ajustar_metrica(panel.V, panel, cfg)
    tickets = baseline.ajustar_metrica(panel.K, panel, cfg)
    con_ajuste_de_mercado = explicados.marcar(panel, cfg, ventas.esp_rapido, tickets.esp_rapido)
    resultado = explicados.marcar_con_patron(panel, cfg, ventas, tickets)

    assert not con_ajuste_de_mercado.compartido[150].any()
    assert resultado.compartido[150].all()
    assert resultado.codigo[151, 0] == explicados.PEQUENO
    assert resultado.evaluable[151, 1]
