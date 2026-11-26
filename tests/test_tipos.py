"""Tipos de alerta (tipos.py) con un panel inventado: 18 locales en tres comunidades, algo más de dos años."""
import numpy as np
import pandas as pd
import pytest

from vigia import tipos
from vigia.config import cargar_config
from vigia.io import FLAGS, Panel

N, LOCALES = 840, 18
INICIO = pd.Timestamp("2024-01-01")
T_ESCALON, T_ZONA = 600, 680           # en el segundo año, con un año previo para la estacionalidad


def _panel(escalon=False, zona=False, verano=False, semilla=1):
    rng = np.random.default_rng(semilla)
    fechas = pd.date_range(INICIO, periods=N)
    comunidades = np.repeat(["norte", "centro", "sur"], LOCALES // 3)
    series = pd.DataFrame({
        "serie_id": [f"R{i:03d}|sala" for i in range(1, LOCALES + 1)],
        "restaurante_id": [f"R{i:03d}" for i in range(1, LOCALES + 1)], "canal": "sala", "pais": "España",
        "zona": comunidades, "provincia": comunidades, "marca": "Burger King",
        "fecha_cierre": pd.NaT,
    })
    semana = np.array([0.9, 0.85, 0.9, 1.0, 1.2, 1.35, 1.1])[fechas.dayofweek.to_numpy()]
    V = 3000 * semana[:, None] * np.exp(rng.normal(0, 0.06, (N, LOCALES)))
    if verano:                                   # el local 0 vende un 40 % más en julio y agosto, todos los años
        V[np.isin(fechas.month, [7, 8]), 0] *= 1.4
    if escalon:                                  # el local 3 (centro) pierde un 35 % y no lo recupera
        V[T_ESCALON:, 6] *= 0.65
    if zona:                                     # toda la comunidad sur cae un 15 % durante 6 semanas
        V[T_ZONA:T_ZONA + 42, 12:18] *= 0.85
    K = V / 12
    flags = {f: np.zeros_like(V) for f in FLAGS}
    return Panel(fechas, series, V, K, flags)


@pytest.fixture(scope="module")
def cfg():
    return cargar_config("config/rbe.yaml", explicados={"periodo_inicio": None})


def _tabla(cfg, **kw):
    return tipos.calcular(cfg, panel=_panel(**kw))


def test_sin_cambios_no_hay_avisos(cfg):
    t = _tabla(cfg)
    assert t[t.tipo_alerta == "movimiento_zona"].empty
    assert len(t[t.tipo_alerta.isin(["cambio_nivel", "cambio_tendencia"])]) <= 1


def test_un_escalon_sale_como_cambio_de_nivel(cfg):
    t = _tabla(cfg, escalon=True)
    x = t[(t.restaurante_id == "R007") & t.tipo_alerta.isin(["cambio_nivel", "cambio_tendencia"])]
    assert len(x) >= 1
    c = x.iloc[0]
    assert c.direccion == "caida" and c.tipo_alerta == "cambio_nivel"
    aviso = (pd.Timestamp(c.fecha_aviso) - (INICIO + pd.Timedelta(days=T_ESCALON))).days
    assert 0 <= aviso <= 28
    assert c.impacto_eur < 0 and c.desviacion_pct < -20


def test_la_estacionalidad_propia_no_es_un_cambio(cfg):
    panel = _panel(verano=True)
    _, aj, _ = tipos.ajuste(cfg, panel)
    corr, _ = tipos.sin_estacionalidad(aj, cfg.tipos)
    julio2 = (panel.fechas.year == 2025) & (panel.fechas.month == 7)
    # sin descontar, el segundo julio sale muy por encima de lo esperado; descontando el año anterior, no
    assert np.nanmedian(aj.e_lento[julio2, 0]) > 0.2
    assert abs(np.nanmedian(corr.e_lento[julio2, 0])) < 0.1
    t = tipos.calcular(cfg, panel=panel)
    jul = t[(t.restaurante_id == "R001") & (t.fecha_inicio >= "2025-06-15") & (t.fecha_inicio <= "2025-08-31")]
    assert jul[jul.tipo_alerta.isin(["cambio_nivel", "cambio_tendencia"])].empty
    # el primer año no se evalúa: no hay con qué comparar
    assert np.isnan(corr.z_lento[:300]).all()


def test_movimiento_de_zona_y_cambios_dentro_de_la_zona(cfg):
    t = _tabla(cfg, zona=True)
    z = t[t.tipo_alerta == "movimiento_zona"]
    assert len(z) == 1
    z = z.iloc[0]
    assert z.comunidad == "sur" and z.direccion == "caida" and z.locales == 6
    assert z.fecha_inicio <= (INICIO + pd.Timedelta(days=T_ZONA + 7)).strftime("%Y-%m-%d")
    sur = t[(t.comunidad == "sur") & t.tipo_alerta.isin(["cambio_nivel", "cambio_tendencia"])
            & (t.fecha_inicio >= z.fecha_inicio) & (t.fecha_inicio <= z.fecha_fin)]
    assert sur.en_zona.all()


def test_formato_comun_y_dias_atipicos():
    ep = pd.DataFrame({"restaurante_id": ["R001"], "canal_reto": ["sala"], "zona": ["Norte"], "provincia": ["Norte"],
                       "direccion": ["caída"], "fecha_inicio": ["2025-03-01"], "fecha_fin": ["2025-03-02"],
                       "fecha_deteccion": ["2025-03-02"], "dias": [2], "estado": ["cerrada"],
                       "desviacion_pct": [-40.0], "impacto_eur": [-800.0]})
    d = tipos.dias_atipicos(ep)
    assert d.columns.tolist() == tipos.COLUMNAS
    assert d.iloc[0].tipo_alerta == "dia_atipico" and d.iloc[0].direccion == "caida"
    r = tipos.resumen(d)
    assert set(r) == set(tipos.TIPOS) and r["dia_atipico"]["episodios"] == 1


def test_para_app_lleva_serie_y_textos():
    # en el panel los cambios se cierran meses antes del final: se amplía lo que cuenta como reciente
    cfg = cargar_config("config/rbe.yaml", explicados={"periodo_inicio": None}, tipos={"app_dias_recientes": 400})
    tabla, app = tipos.calcular(cfg, panel=_panel(escalon=True, zona=True), con_app=True)
    assert app, "los cambios y la zona abiertos o recientes van a la app"
    local = [x for x in app if x["ambito"] == "local" and x["rid"] == "R007"]
    assert local and len(local[0]["r"]) == len(local[0]["e"]) and local[0]["i0"] <= local[0]["t0"]
    zona = [x for x in app if x["tipo"] == "movimiento_zona"]
    assert zona and len(zona[0]["sem"]) == len(zona[0]["semA"])
    import json
    json.dumps(app, allow_nan=False)                      # la app no admite NaN en el JSON
    for x in app:
        assert x["titulo"] and x["texto"] and x["revisar"] and "nan" not in x["titulo"].lower()
        assert not any(p in (x["titulo"] + x["texto"]).lower() for p in ("cusum", "z-score", "residuo", "baseline"))


def test_un_solo_local_no_mueve_su_zona(cfg):
    """El local que cae un 35 % arrastra la suma de su comunidad (6 locales), pero no la mediana: no hay zona."""
    t = _tabla(cfg, escalon=True)
    assert t[t.tipo_alerta == "movimiento_zona"].empty
    assert not t[t.restaurante_id == "R007"].en_zona.any()


def test_para_app_dice_cuando_lo_habria_visto_la_revision_semanal():
    cfg = cargar_config("config/rbe.yaml", explicados={"periodo_inicio": None}, tipos={"app_dias_recientes": 400})
    _, app = tipos.calcular(cfg, panel=_panel(escalon=True), con_app=True)
    x = next(a for a in app if a["rid"] == "R007")
    s = x["semanal"]
    assert s["umbral"] == 27.5 and s["semanas"] == 2
    # el escalón del 35 % se ve también en la semana cerrada; la diferencia con Vigía es de pocas semanas
    assert s["t"] is not None and abs(s["dias"]) <= 28 and (s["eur"] is None or s["eur"] >= 0)
