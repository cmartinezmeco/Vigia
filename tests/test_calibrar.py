"""Calibración: no lee lo posterior, elige una zona estable y solo adopta si mejora en la validación."""
import numpy as np
import pandas as pd
import pytest

from test_banco import datos  # noqa: F401  (conjunto pequeño con el formato del reto)
from vigia import calibrar as c
from vigia import reto


def _tabla(notas):
    """Tabla con todas las combinaciones de la ventana actual; `notas` es función de (z, banda, compartido)."""
    filas = [{**k, "f1": notas(k), "alertas_dia": 5.0} for k in c.combinaciones() if k["ventana"] == c.actual()["ventana"]]
    return pd.DataFrame(filas)


def test_los_umbrales_salen_de_la_configuracion():
    from vigia.config import RAIZ, cargar_config
    u = cargar_config(RAIZ / "config" / "rbe.yaml")["reto"]
    assert (reto.UMBRAL_Z, reto.BANDA_PCT, reto.SEMANAS) == (u["umbral_z"], u["banda_pct"], u["semanas"])
    assert c.a_config(c.actual()) == dict(u)


def test_la_rejilla_incluye_lo_actual_y_septiembre_no_se_toca():
    assert c.actual() in c.combinaciones()
    assert c.AJUSTE[1] < c.VALIDACION[0] and c.VALIDACION[1] < "2026-09-01"
    assert not set(c.SEMILLAS_AJUSTE) & set(c.SEMILLAS_VALIDACION)


def test_prefiere_la_zona_estable_al_pico():
    def notas(k):
        if k["compartido"] != 1.0:
            return 0.1
        if (k["umbral_z"], k["banda_pct"]) == (3.0, 0.45):
            return 0.505                                                     # pico aislado
        return 0.50 if abs(k["umbral_z"] - 4.0) <= 0.5 and abs(k["banda_pct"] - 0.35) <= 0.06 else 0.1
    e = c.elegir(_tabla(notas), c.actual())
    assert (e["umbral_z"], e["banda_pct"]) == (4.0, 0.35)


def test_descarta_lo_que_operaciones_no_podria_revisar():
    t = _tabla(lambda k: 0.5)
    t.loc[t.umbral_z < 4.0, ["f1", "alertas_dia"]] = [0.9, c.MAX_ALERTAS_DIA + 1]
    assert c.elegir(t, c.actual())["umbral_z"] >= 4.0
    t["alertas_dia"] = 999
    assert c.elegir(t, c.actual()) == c.actual()


def test_a_igualdad_se_queda_lo_actual():
    t = _tabla(lambda k: 0.5)
    assert c.elegir(t, c.actual()) == c.actual()


def test_recortar_borra_el_futuro(datos):  # noqa: F811
    corte = str(datos.fechas[200].date())
    D = c.recortar(datos, corte)
    assert D.T == 201 and D.fechas[-1] == datos.fechas[200] and all(len(v) == 201 for v in D.cal.values())
    r1, r2 = reto.referencia_historica(D, ventana_escala=100), reto.referencia_historica(datos, ventana_escala=100)
    a, b = r1.zv[:150], r2.zv[:150]
    ok = np.isfinite(a) & np.isfinite(b)
    assert ok.any() and np.allclose(a[ok], b[ok])                            # con ventana, el futuro no cambia el pasado


@pytest.fixture(scope="module")
def prueba(datos):  # noqa: F811
    f = datos.fechas
    tramos = {"ajuste": (str(f[0].date()), str(f[int(len(f) * 0.7)].date())),
              "validacion": (str(f[int(len(f) * 0.7) + 1].date()), str(f[-30].date()))}
    rej = [{**c.actual(), "umbral_z": z} for z in (4.0, 5.0)]
    return c.calibrar(datos, log=lambda *_: None, rejilla=rej, semillas=(1,), cantidades=(40,), semillas_val=(2,), cantidades_val=(20,), **tramos)


def test_solo_adopta_si_mejora_en_validacion(prueba):
    r = prueba
    assert r["adopta"] == (r["candidata"] != r["actual"] and r["mejora"] >= c.MEJORA_MIN)
    assert r["elegida"] == (r["candidata"] if r["adopta"] else r["actual"])
    assert r["tabla"].f1.between(0, 1).all() and (r["tabla"].alertas_dia >= 0).all()
    assert "AJUSTE" in c.resumen(r) and "VALIDACIÓN" in c.resumen(r)


def test_misma_entrada_mismo_resultado(datos):  # noqa: F811
    tramo = (str(datos.fechas[0].date()), str(datos.fechas[-1].date()))
    x = [c.probar(datos, tramo, [c.actual()], (5,), (30,)) for _ in range(2)]
    pd.testing.assert_frame_equal(*x)
