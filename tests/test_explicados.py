"""Días con explicación y días compartidos (issue 29).

Las pruebas de reglas usan un conjunto pequeño inventado con el formato de RBE. Las de recuentos usan los datos
reales de data/rbe/ y se saltan si no están.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from vigia import explicados as E
from vigia.config import RAIZ, cargar_config
from vigia.io import cargar_datos, construir_panel

INICIO = pd.Timestamp("2024-01-08")            # lunes
N_DIAS, N_REST = 120, 12
VISPERA, FESTIVO = 31, 32                      # jueves víspera de un festivo local el viernes
VIERNES_NORMAL = 25
APERTURA = 50                                  # R012 abre este día
COMPARTIDO = 60                                # todos los restaurantes caen a la vez
CIERRE = (70, 79)                              # R011 cierra 10 días (reforma)


def _dia(i):
    return INICIO + pd.Timedelta(days=i)


@pytest.fixture(scope="module")
def mini(tmp_path_factory):
    d = tmp_path_factory.mktemp("rbe")
    rng = np.random.default_rng(0)
    filas = []
    for k in range(1, N_REST + 1):
        r = f"R{k:03d}"
        for i in range(N_DIAS):
            if r == "R012" and i < APERTURA:
                continue
            if r == "R011" and CIERRE[0] <= i <= CIERRE[1]:
                continue
            factor = 0.4 if i == COMPARTIDO else 1.0
            v = 1000 * factor * (1 + rng.normal(0, .03))
            filas.append((r, _dia(i), "sala", round(v, 2), int(v / 12)))
            if r == "R001":                                   # un domicilio muy pequeño
                filas.append((r, _dia(i), "domicilio", 90.0, 6))
    v = pd.DataFrame(filas, columns=["restaurante_id", "fecha", "canal", "ventas", "tickets"])
    v["ticket_medio"] = (v.ventas / v.tickets).round(2)
    v["fecha"] = v.fecha.dt.strftime("%Y-%m-%d")
    v.to_csv(d / "ventas_diarias.csv", index=False)

    ult = _dia(N_DIAS - 1).strftime("%Y-%m-%d")
    rest = [(f"R{k:03d}", "Burger King", "España", "madrid", "madrid", "fs", "n", "ordinal", "prime", "no", "si", "c",
             "estandar", _dia(APERTURA if k == 12 else 0).strftime("%Y-%m-%d"), ult) for k in range(1, N_REST + 1)]
    pd.DataFrame(rest, columns=["restaurante_id", "marca", "pais", "comunidad_autonoma", "provincia", "tipologia",
                                "tamano", "ubicacion", "imagen", "terraza", "autoking", "distancia_reparto", "estado",
                                "primera_venta", "ultima_venta"]).to_csv(d / "restaurantes.csv", index=False)

    cal = [{"fecha": _dia(i).strftime("%Y-%m-%d"), "comunidad_autonoma": "madrid", "provincia": "madrid",
            "dia_semana": _dia(i).day_of_week + 1,
            "tipo_festivo": "local_holidays" if i == FESTIVO else "", "laborable": int(i != FESTIVO),
            "vispera_festivo": int(i == VISPERA), "post_festivo": 0, "puente": 0, "fin_de_semana_largo": "",
            "navidad": 0, "semana_santa": 0, "fecha_especial": "",
            # trampa: tipo_dia marca los viernes como «vispera» y los sábados como «festivo»
            "tipo_dia": {4: "vispera", 5: "festivo", 6: "festivo_final"}.get(_dia(i).day_of_week, "laborable"),
            "periodo_especial": 0} for i in range(N_DIAS)]
    pd.DataFrame(cal).to_csv(d / "calendario.csv", index=False)

    cfg = cargar_config(RAIZ / "config" / "rbe.yaml",
                        datos={"dir": str(d), "cache_parquet": False},
                        explicados={"periodo_inicio": None, "periodo_fin": None, "compartido_min_restaurantes": 8})
    panel = construir_panel(cargar_datos(cfg))
    return panel, E.marcar(panel, cfg)


def _sala(panel, r):
    s = panel.series
    return s.index[(s.restaurante_id == r) & (s.canal == "sala")][0]


def test_viernes_normal_se_evalua(mini):
    panel, ex = mini
    j = _sala(panel, "R003")
    assert _dia(VIERNES_NORMAL).day_of_week == 4
    assert ex.evaluable[VIERNES_NORMAL, j] and ex.motivo[VIERNES_NORMAL, j] == ""


def test_vispera_y_festivo_de_la_provincia_no_se_evaluan(mini):
    panel, ex = mini
    j = _sala(panel, "R003")
    assert not ex.evaluable[VISPERA, j] and ex.motivo[VISPERA, j] == "Víspera de festivo"
    assert not ex.evaluable[FESTIVO, j] and ex.motivo[FESTIVO, j] == "Festivo local en la provincia"


def test_las_semanas_tras_la_apertura_no_se_evaluan(mini):
    panel, ex = mini
    j = _sala(panel, "R012")
    assert not ex.evaluable[APERTURA, j] and not ex.evaluable[APERTURA + 55, j]
    assert "apertura" in ex.motivo[APERTURA + 10, j]
    assert ex.codigo[APERTURA + 56, j] != E.APERTURA
    # Los que ya estaban abiertos al empezar los datos no son aperturas
    assert not ex.reglas["apertura"][:, _sala(panel, "R003")].any()


def test_dia_en_que_todos_caen_es_compartido(mini):
    panel, ex = mini
    for r in ("R002", "R007"):
        j = _sala(panel, r)
        assert ex.compartido[COMPARTIDO, j] and not ex.evaluable[COMPARTIDO, j]
        assert ex.motivo[COMPARTIDO, j].startswith("Día compartido") and "caen" in ex.motivo[COMPARTIDO, j]
    assert not ex.compartido[COMPARTIDO - 7, _sala(panel, "R002")]


def test_alrededor_de_un_cierre_largo_no_se_evalua(mini):
    panel, ex = mini
    j = _sala(panel, "R011")
    assert len(ex.cierres_largos) == 1 and ex.cierres_largos.dias.iloc[0] == 10
    assert ex.codigo[CIERRE[0] - 7, j] == E.REFORMA and ex.codigo[CIERRE[1] + 7, j] == E.REFORMA
    assert ex.codigo[CIERRE[0] - 8, j] != E.REFORMA and ex.codigo[CIERRE[1] + 8, j] != E.REFORMA


def test_canal_muy_pequeno_no_se_evalua(mini):
    panel, ex = mini
    s = panel.series
    j = s.index[(s.restaurante_id == "R001") & (s.canal == "domicilio")][0]
    assert ex.codigo[40, j] == E.PEQUENO and "pequeño" in ex.motivo[40, j]


def test_cada_fila_tiene_evaluable_y_motivo(mini):
    panel, ex = mini
    t = E.tabla(panel, ex)
    assert len(t) == int((~np.isnan(panel.V[:, panel.series.entrega.to_numpy()])).sum())
    assert {"evaluable", "motivo_exclusion"} <= set(t.columns)
    assert (t.evaluable == (t.motivo_exclusion == "")).all()
    assert set(t.canal) <= {"sala", "domicilio", "autoking"}


# ---------------------------------------------------------------- con los datos reales (si están en data/rbe/)
RBE = RAIZ / "data" / "rbe"
reales = pytest.mark.skipif(not (RBE / "ventas_diarias.csv").exists(), reason="sin los datos de RBE en data/rbe/")


@pytest.fixture(scope="module")
def rbe():
    cfg = cargar_config(RAIZ / "config" / "rbe.yaml")
    panel = construir_panel(cargar_datos(cfg))
    return panel, E.marcar(panel, cfg)


@reales
def test_recuentos_coinciden_con_el_plan(rbe):
    panel, ex = rbe
    cols = panel.series.entrega.to_numpy()
    fila = ~np.isnan(panel.V[:, cols])
    dentro = fila & ~ex.reglas["fuera_periodo"][:, cols]
    assert int(dentro.sum()) == 1_340_776                     # filas evaluables desde el 05/08/2023
    assert int((ex.reglas["apertura"][:, cols] & dentro).sum()) == 13_406
    assert int((ex.reglas["cierre"][:, cols] & dentro).sum()) == 1_372
    c = ex.cierres_largos
    assert len(c) == 89 and c.restaurante_id.nunique() == 64


@reales
def test_el_apagon_es_un_dia_compartido(rbe):
    panel, ex = rbe
    t = int(np.flatnonzero(panel.fechas == pd.Timestamp("2025-04-28"))[0])
    cols = panel.series.entrega.to_numpy()
    fila = ~np.isnan(panel.V[t, cols])
    assert ex.compartido[t, cols][fila].mean() > 0.9
