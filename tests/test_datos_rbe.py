"""Carga de los datos de RBE (issue 26).

Las pruebas de formato usan ficheros pequeños inventados con la forma de los de RBE. Las de recuentos usan los datos
reales de data/rbe/ y se saltan si no están (no se suben al repositorio).
"""
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from vigia.config import RAIZ, cargar_config
from vigia.io import NACIONAL, TOTAL, cargar_datos, construir_panel

CAL_COLS = ["fecha", "comunidad_autonoma", "provincia", "dia_semana", "tipo_festivo", "laborable", "vispera_festivo",
            "post_festivo", "puente", "fin_de_semana_largo", "navidad", "semana_santa", "fecha_especial", "tipo_dia",
            "periodo_especial"]


def _cfg(d: Path, **extra):
    return cargar_config(RAIZ / "config" / "rbe.yaml", datos={"dir": str(d), "cache_parquet": False, **extra})


@pytest.fixture
def mini(tmp_path):
    """Tres restaurantes inventados, 10 días, dos provincias. R003 no tiene maestro."""
    fechas = pd.date_range("2024-03-01", periods=10, freq="D")
    filas = []
    for r in ("R001", "R002", "R003"):
        for f in fechas:
            filas.append((r, f, "sala", 1000.0, 80))
            if r == "R001" and f >= fechas[3]:                 # R001 da de alta el domicilio el cuarto día
                filas.append((r, f, "domicilio", 400.0, 20))
    v = pd.DataFrame(filas, columns=["restaurante_id", "fecha", "canal", "ventas", "tickets"])
    v = v[~((v.restaurante_id == "R002") & (v.canal == "sala") & (v.fecha == fechas[5]))]   # un hueco: día sin fila
    v["ticket_medio"] = (v.ventas / v.tickets).round(2)
    v["fecha"] = v.fecha.dt.strftime("%Y-%m-%d")
    v.to_csv(tmp_path / "ventas_diarias.csv", index=False)

    pd.DataFrame([
        ("R001", "Burger King", "España", "madrid", "madrid", "fs", "g", "ordinal", "prime", "no", "si", "-", "estandar",
         "2024-03-01", "2024-03-10"),
        ("R002", "Burger King", "España", "cataluna", "barcelona", "il", "n", "mall", "royal", "no", "no", "c",
         "estandar", "2024-03-01", "2024-03-10"),
        ("R003", "Burger King", "", "", "", "", "", "", "", "", "", "", "", "2024-03-01", "2024-03-10"),
    ], columns=["restaurante_id", "marca", "pais", "comunidad_autonoma", "provincia", "tipologia", "tamano",
                "ubicacion", "imagen", "terraza", "autoking", "distancia_reparto", "estado", "primera_venta",
                "ultima_venta"]).to_csv(tmp_path / "restaurantes.csv", index=False)

    cal = []
    for prov, ca in (("madrid", "madrid"), ("barcelona", "cataluna"), ("sevilla", "andalucia")):
        for f in fechas:
            local = prov == "madrid" and f == fechas[2]          # festivo solo de Madrid
            nacional = f == fechas[7]                            # festivo de todas
            cal.append({"fecha": f.strftime("%Y-%m-%d"), "comunidad_autonoma": ca, "provincia": prov,
                        "dia_semana": f.day_of_week + 1,
                        "tipo_festivo": "local_holidays" if local else ("national_holidays" if nacional else ""),
                        "laborable": 0 if (local or nacional) else 1, "vispera_festivo": int(f == fechas[6]),
                        "post_festivo": 0, "puente": 0, "fin_de_semana_largo": "", "navidad": 0, "semana_santa": 0,
                        "fecha_especial": "", "tipo_dia": "laborable", "periodo_especial": 0})
    pd.DataFrame(cal, columns=CAL_COLS).to_csv(tmp_path / "calendario.csv", index=False)
    return tmp_path, fechas


def test_lee_ventas_diarias_por_nombre_configurable(mini):
    d, _ = mini
    datos = cargar_datos(_cfg(d))
    assert len(datos["ventas"]) == 10 * 3 + 7 - 1
    with pytest.raises(FileNotFoundError, match="otro_nombre"):
        cargar_datos(_cfg(d, ficheros={"ventas": "otro_nombre"}))


def test_un_dia_sin_fila_no_se_convierte_en_cero(mini):
    d, fechas = mini
    p = construir_panel(cargar_datos(_cfg(d)))
    j = p.series.index[(p.series.restaurante_id == "R002") & (p.series.canal == "sala")][0]
    assert np.isnan(p.V[5, j]) and np.isnan(p.K[5, j])
    assert not np.isnan(p.V[4, j]) and not np.isnan(p.V[6, j])
    entregables = p.series.entrega.values
    assert not (p.V[:, entregables] == 0).any()
    # Antes del alta del domicilio no hay ceros: son días sin servicio
    k = p.series.index[(p.series.restaurante_id == "R001") & (p.series.canal == "domicilio")][0]
    assert np.isnan(p.V[:3, k]).all()


def test_calendario_se_cruza_por_fecha_y_provincia(mini):
    d, _ = mini
    p = construir_panel(cargar_datos(_cfg(d)))
    sala = {r: p.series.index[(p.series.restaurante_id == r) & (p.series.canal == "sala")][0]
            for r in ("R001", "R002", "R003")}
    fest = p.flags["festivo"]
    assert fest[2, sala["R001"]] == 1 and fest[2, sala["R002"]] == 0      # el festivo local solo es de Madrid
    assert fest[7, sala["R001"]] == 1 and fest[7, sala["R002"]] == 1      # el nacional, de todas
    assert p.flags["no_lectivo"][6, sala["R002"]] == 1                    # víspera de festivo
    assert p.calendario["tipo_festivo"][2, sala["R001"]] == "local_holidays"
    assert set(p.calendario) >= {"tipo_festivo", "vispera_festivo", "post_festivo", "puente", "navidad",
                                 "semana_santa", "fecha_especial", "tipo_dia", "periodo_especial"}


def test_restaurante_sin_maestro_tiene_serie_y_calendario_de_respaldo(mini):
    d, _ = mini
    datos = cargar_datos(_cfg(d))
    r3 = datos["restaurantes"].set_index("restaurante_id").loc["R003"]
    assert r3.pais == "España" and r3.provincia == "N/D"
    p = construir_panel(datos)
    s = p.series[(p.series.restaurante_id == "R003") & (p.series.canal == "sala")]
    j = s.index[0]
    assert bool(s.calendario_respaldo.iloc[0]) and not np.isnan(p.V[:, j]).all()
    assert p.flags["festivo"][7, j] == 1          # festivo de todas las provincias
    assert p.flags["festivo"][2, j] == 0          # el local de una sola provincia, no
    assert NACIONAL not in set(p.series.provincia)


def test_apertura_cierre_y_alta_baja_de_cada_canal(mini):
    d, fechas = mini
    datos = cargar_datos(_cfg(d))
    r1 = datos["restaurantes"].set_index("restaurante_id").loc["R001"]
    assert r1.fecha_apertura == fechas[0] and r1.fecha_cierre == fechas[-1]
    p = construir_panel(datos)
    dom = p.series[(p.series.restaurante_id == "R001") & (p.series.canal == "domicilio")].iloc[0]
    assert dom.alta_canal == fechas[3] and dom.baja_canal == fechas[-1]


def test_la_serie_total_no_se_entrega(mini):
    d, _ = mini
    p = construir_panel(cargar_datos(_cfg(d)))
    assert not p.series[p.series.canal == TOTAL].entrega.any()
    assert set(p.series[p.series.entrega].canal) <= {"sala", "domicilio", "autoking"}


# ---------------------------------------------------------------- con los datos reales (si están en data/rbe/)
RBE = RAIZ / "data" / "rbe"
reales = pytest.mark.skipif(not (RBE / "ventas_diarias.csv").exists(), reason="sin los datos de RBE en data/rbe/")


@pytest.fixture(scope="module")
def rbe():
    cfg = cargar_config(RAIZ / "config" / "rbe.yaml")
    datos = cargar_datos(cfg)
    return datos, construir_panel(datos)


@reales
def test_recuentos_coinciden_con_el_enunciado(rbe):
    datos, p = rbe
    v, cal = datos["ventas"], datos["calendario"]
    assert len(v) == 1_377_194 and v.restaurante_id.nunique() == 541
    por_canal = v.groupby("canal").agg(restaurantes=("restaurante_id", "nunique"), filas=("fecha", "size"))
    assert por_canal.to_dict("index") == {"autoking": {"restaurantes": 330, "filas": 352_798},
                                          "domicilio": {"restaurantes": 454, "filas": 446_597},
                                          "sala": {"restaurantes": 541, "filas": 577_799}}
    assert len(cal) == 57_024 and cal.fecha.nunique() == 1_188 and cal.provincia.nunique() == 48
    assert p.T == 1_188 and p.series.entrega.sum() == 1_325
    entregables = p.series.entrega.values
    assert int((~np.isnan(p.V[:, entregables])).sum()) == 1_377_194      # ni una fila de más: ningún hueco relleno
    assert not (p.V[:, entregables] == 0).any()


@reales
def test_los_11_sin_maestro_tienen_serie_y_calendario(rbe):
    datos, p = rbe
    resp = p.series[p.series.calendario_respaldo & p.series.entrega]
    assert resp.restaurante_id.nunique() == 11
    assert (~np.isnan(p.V[:, resp.index])).any(axis=0).all()
    assert p.flags["festivo"][:, resp.index].sum(axis=0).min() > 0


@reales
def test_carga_en_menos_de_30_segundos():
    cfg = cargar_config(RAIZ / "config" / "rbe.yaml")
    cargar_datos(cfg)                                    # primera vez: crea la caché en parquet
    t = time.perf_counter()
    construir_panel(cargar_datos(cfg))
    assert time.perf_counter() - t < 30
    assert (RBE / ".cache" / "ventas_diarias.parquet").exists()
