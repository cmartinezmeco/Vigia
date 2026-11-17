import numpy as np
import pandas as pd

from vigia import io, pipeline, report, synth
from vigia.config import cargar_config


def test_dataset_sintetico_tiene_la_forma_del_reto(datos):
    d, _ = datos
    assert {"restaurante_id", "fecha", "canal", "ventas", "tickets"} <= set(d["ventas"].columns)
    assert {"marca", "pais", "provincia", "zona", "tipologia", "fecha_apertura", "fecha_cierre"} <= set(d["restaurantes"].columns)
    assert {"festivo", "no_lectivo", "evento", "campania"} <= set(d["calendario"].columns)
    assert set(d["etiquetas"].tipo) == {"puntual", "cambio_nivel", "cambio_tendencia", "mercado"}


def test_agregar_tickets_reproduce_el_agregado(datos):
    d, _ = datos
    tk = synth.muestra_tickets(d["ventas"], n_restaurantes=1, dias=5)
    ag = io.agregar_tickets(tk)
    ref = d["ventas"].merge(ag, on=["restaurante_id", "fecha", "canal"], suffixes=("", "_ag"))
    assert len(ref) == len(ag)
    assert (ref.tickets == ref.tickets_ag).all()
    assert np.allclose(ref.ventas, ref.ventas_ag, atol=0.05 * ref.tickets.max())


def test_tabla_de_alertas_tiene_las_columnas_que_pide_el_reto(resultado):
    t = resultado.tabla()
    for col in ["restaurante", "fecha_inicio", "canal", "metrica", "tipo_alerta", "score", "impacto_eur",
                "explicacion", "recomendacion"]:
        assert col in t.columns
    assert t.score.between(0, 100).all()
    assert t.explicacion.str.len().min() > 40


def test_deteccion_supera_un_minimo_de_calidad(resultado):
    g = resultado.metricas["global"]
    assert g["f1"] > 0.6, g
    assert g["precision"] > 0.7, g
    assert resultado.metricas["top_k"][10]["precision_at_k"] >= 0.8


def test_sin_anomalias_casi_no_hay_alertas(tmp_path):
    synth.generar(tmp_path, semilla=5, n_restaurantes=16, tasa_puntuales=0, tasa_cambios=0, choques_mercado=0)
    (tmp_path / "etiquetas.csv").unlink()
    res = pipeline.ejecutar(cargar_config(datos={"dir": str(tmp_path)}), verbose=False)
    dias_serie = np.isfinite(res.aj_v.z_rapido).sum()
    # menos de 1 alerta por cada 1.000 días·serie cuando no ha pasado nada
    assert len(res.alertas) / dias_serie < 1 / 1000
    assert res.metricas is None


def test_explicaciones_sin_jerga_tecnica(resultado):
    texto = " ".join(resultado.alertas.explicacion.str.lower()) + " ".join(resultado.alertas.recomendacion.str.lower())
    for palabra in ["z-score", "cusum", "outlier", "baseline", "residuo", "mad", "isolation"]:
        assert f" {palabra} " not in f" {texto} "


def test_no_hay_fuga_de_futuro(datos):
    """La rareza de un día no cambia si se borran los días posteriores (salvo calendario, que se congela)."""
    d, carpeta = datos
    cfg = cargar_config(datos={"dir": str(carpeta)})
    from vigia import baseline
    completo = io.construir_panel(d)
    corte = completo.fechas[-120]
    recortado = dict(d, ventas=d["ventas"][d["ventas"].fecha <= corte], calendario=d["calendario"][d["calendario"].fecha <= corte])
    p2 = io.construir_panel(recortado)
    a1 = baseline.ajustar_metrica(completo.V, completo, cfg, fecha_corte_ajuste=str(corte.date()))
    a2 = baseline.ajustar_metrica(p2.V, p2, cfg, fecha_corte_ajuste=str(corte.date()))
    comunes = [s for s in p2.series.serie_id if s in set(completo.series.serie_id)]
    i1 = completo.series.set_index("serie_id").index.get_indexer(comunes)
    i2 = p2.series.set_index("serie_id").index.get_indexer(comunes)
    z1, z2 = a1.z_rapido[: p2.T - 1][:, i1], a2.z_rapido[: p2.T - 1][:, i2]
    ok = np.isfinite(z1) & np.isfinite(z2)
    assert ok.sum() > 1000
    assert np.nanmax(np.abs(z1[ok] - z2[ok])) < 1e-6


def test_aplicacion_web_se_genera(resultado, tmp_path):
    ruta = report.generar_panel(resultado, tmp_path / "app.html")
    html = ruta.read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>") and '"alertas":[' in html
    for marcador in ("/*__DATOS__*/null", "/*__CSS__*/", "/*__JS__*/"):
        assert marcador not in html


def test_datos_de_la_aplicacion_son_coherentes(resultado):
    d = report.datos_panel(resultado)
    ids = {r["id"] for r in d["restaurantes"]}
    assert set(d["matriz"]) == ids
    assert all(len(v) == d["n_sem"] for v in d["matriz"].values())
    assert all(len(s["r"]) == d["n_dias"] == len(s["e"]) for s in d["series"].values())
    for a in d["alertas"]:
        assert a["tipo_alerta"] == "mercado" or a["k"] in d["series"]
        assert a["t1"] < d["n_dias"]
