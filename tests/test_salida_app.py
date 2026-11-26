"""La app lee lo mismo que se entrega: `vigia detectar` deja en outputs/rbe las alertas de anomalias.csv (issue 104)."""
import pandas as pd
import pytest

from vigia import api, contrato, reto

from test_reto import mini  # noqa: F401  (el mismo conjunto pequeño con formato RBE)


@pytest.fixture(scope="module")
def detectado(mini, tmp_path_factory):  # noqa: F811
    pytest.importorskip("pyarrow")
    salida = tmp_path_factory.mktemp("salida")
    reto.ejecutar(mini, salida, usar_modelo=False, verbose=False)
    return salida, pd.read_csv(salida / "anomalias.csv")


def test_la_api_cuenta_las_mismas_alertas_que_la_entrega(detectado):
    salida, entrega = detectado
    assert len(entrega) > 0
    datos = api.DatosAPI(salida / "rbe")
    assert datos.estado()["sinteticos"] is False
    assert datos.historico(por_pagina=200)["total"] == len(entrega)
    for fecha, n in entrega.fecha.value_counts().items():
        dia = datos.dia(fecha)
        assert dia["resumen"]["alertas"] == n
        assert contrato.validar_respuesta("dia", dia, fecha) == []
        filas = entrega[entrega.fecha == fecha]
        claves = {(a["restaurante_id"], a["canal"], a["tipo"]) for a in dia["alertas"]}
        assert claves == set(zip(filas.restaurante_id, filas.canal, filas.tipo))


def test_cada_alerta_cumple_el_contrato_y_conserva_sus_cifras(detectado):
    salida, entrega = detectado
    datos = api.DatosAPI(salida / "rbe")
    alertas = datos.leer("alertas")
    assert all(contrato.validar_alerta(a) == [] for a in alertas)
    porclave = entrega.set_index(["restaurante_id", "canal", "fecha"])
    for a in alertas:
        fila = porclave.loc[(a["restaurante_id"], a["canal"], a["fecha"])]
        assert a["tipo"] == fila.tipo and a["score"] == pytest.approx(fila.score, abs=1e-4)
        assert a["ventas_esperadas"] == pytest.approx(fila.ventas_esperadas, abs=0.01)


def test_la_serie_marca_la_alerta_y_no_evalua_el_festivo(detectado):
    salida, entrega = detectado
    datos = api.DatosAPI(salida / "rbe")
    a = entrega.sort_values("score", ascending=False).iloc[0]
    serie = datos.serie(a.restaurante_id, a.canal, fecha=a.fecha)
    assert contrato.validar_respuesta("serie", serie, a.fecha) == []
    punto = serie["puntos"][-1]
    assert punto["fecha"] == a.fecha and punto["alerta_id"] and punto["evaluable"]
    assert punto["ventas_banda"][0] < punto["ventas_esperadas"] < punto["ventas_banda"][1]
    festivo = datos.serie("R001", "sala", fecha="2024-05-15")["puntos"][-1]   # San Isidro en Madrid
    assert festivo["evaluable"] is False and festivo["motivo_exclusion"]
