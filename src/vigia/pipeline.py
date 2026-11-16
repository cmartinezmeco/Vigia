"""Orquestación de extremo a extremo: datos -> esperado -> detección -> prioridad -> explicación -> salidas."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import baseline, detect, evaluate, explain, prioritize
from .config import RAIZ, Cfg
from .io import TOTAL, Panel, cargar_datos, construir_panel

COLUMNAS_TABLA = [
    "alerta_id", "prioridad", "score", "restaurante_id", "restaurante", "marca", "pais", "provincia", "zona",
    "canal", "metrica", "tipo_alerta", "tipo_negocio", "direccion", "fecha_inicio", "fecha_fin", "fecha_deteccion",
    "dias", "estado", "real_eur", "esperado_eur", "desviacion_pct", "impacto_eur", "desviacion_actual_pct",
    "impacto_proyectado_4s_eur", "palanca", "tickets_pct", "ticket_medio_pct", "comparables_pct", "calendario",
    "confianza", "confianza_motivo", "severidad", "persistencia", "rareza", "alertas_previas_12m",
    "canales_afectados", "agrupada_en", "titulo", "explicacion", "recomendacion",
]


@dataclass
class Resultado:
    cfg: Cfg
    panel: Panel
    aj_v: baseline.Ajuste
    aj_k: baseline.Ajuste
    if_pct: np.ndarray | None
    alertas: pd.DataFrame          # tabla completa (con columnas internas j, t_ini, t_fin)
    etiquetas: pd.DataFrame | None
    metricas: dict | None

    def tabla(self, solo_principales: bool = False) -> pd.DataFrame:
        al = self.alertas
        if solo_principales:
            al = al[al.agrupada_en == ""]
        return al[[c for c in COLUMNAS_TABLA if c in al.columns]]

    def serie(self, alerta_id: str, margen: int = 70) -> pd.DataFrame:
        """Serie real vs. esperado alrededor de una alerta (para pintarla)."""
        a = self.alertas.set_index("alerta_id").loc[alerta_id]
        return serie_alerta(self, a, margen)


def serie_alerta(res: Resultado, a, margen: int = 70) -> pd.DataFrame:
    j, T = int(a["j"]), res.panel.T
    t0, t1 = max(0, int(a["t_ini"]) - margen), min(T, int(a["t_fin"]) + 22)
    sl = slice(t0, t1)
    v = res.aj_v
    if a["tipo_alerta"] == "mercado":
        cols = np.where(v.grupo == a["grupo_comparables"])[0]
        real = np.nansum(v.y[sl][:, cols], axis=1)
        esp = np.nansum(v.y[sl][:, cols] / np.exp(v.m_bruto[sl][:, cols]), axis=1)
        s = np.full(len(real), 0.03)
    else:
        real, esp, s = v.y[sl, j], v.esp_rapido[sl, j].copy(), v.s_rapido[sl, j]
        if a["tipo_alerta"] in ("cambio_nivel", "cambio_tendencia", "recuperacion"):
            # Dentro del episodio se enseña la referencia "de antes del cambio"
            a0, a1 = int(a["t_ini"]) - t0, min(int(a["t_fin"]), int(a["t_ini"]) + prioritize.VENTANA_REF) - t0 + 1
            esp[a0:a1] = v.esp_lento[sl, j][a0:a1]
            # Más allá, la referencia lenta ya incorpora el cambio: se prolonga la última semana "limpia"
            for i in range(a1, int(a["t_fin"]) - t0 + 1):
                esp[i] = esp[i - 7] if i - 7 >= 0 else np.nan
    return pd.DataFrame({"fecha": res.panel.fechas[sl], "real": real, "esperado": esp,
                         "banda_inf": esp * np.exp(-2.5 * s), "banda_sup": esp * np.exp(2.5 * s),
                         "en_alerta": (np.arange(t0, t1) >= int(a["t_ini"])) & (np.arange(t0, t1) <= int(a["t_fin"]))})


def ejecutar(cfg: Cfg, datos: dict | None = None, verbose: bool = True) -> Resultado:
    def log(msg: str) -> None:
        if verbose:
            print(msg, flush=True)

    datos = datos or cargar_datos(cfg)
    panel = construir_panel(datos)
    log(f"[1/5] Datos: {panel.series.restaurante_id.nunique()} restaurantes · {panel.S} series (restaurante·canal) · "
        f"{panel.T} días ({panel.fechas[0].date()} → {panel.fechas[-1].date()})")
    aj_v = baseline.ajustar_metrica(panel.V, panel, cfg)
    aj_k = baseline.ajustar_metrica(panel.K, panel, cfg)
    log("[2/5] Patrón esperado calculado (referencias rápida y lenta, calendario, comparables)")
    ep = detect.detectar(panel, aj_v, cfg)
    if_pct = detect.segunda_opinion_if(aj_v, aj_k, cfg) if cfg.deteccion.usar_isolation_forest else None
    log(f"[3/5] Episodios detectados: {len(ep)}")
    alertas = prioritize.medir(panel, aj_v, aj_k, ep, if_pct, cfg)
    alertas = explain.anotar(alertas)
    log(f"[4/5] Alertas priorizadas y explicadas: {len(alertas)} "
        f"({int((alertas.agrupada_en == '').sum()) if len(alertas) else 0} principales)")
    etiquetas, metricas = datos.get("etiquetas"), None
    if etiquetas is not None and len(alertas):
        metricas = evaluate.evaluar(alertas, etiquetas, cfg)
        log("[5/5] Evaluación contra etiquetas:\n" + evaluate.resumen_texto(metricas))
    else:
        log("[5/5] Sin etiquetas: se omite F1 (usar backtesting + revisión experta del top de alertas)")
    return Resultado(cfg, panel, aj_v, aj_k, if_pct, alertas, etiquetas, metricas)


def guardar(res: Resultado, dir_salida: str | Path | None = None) -> Path:
    out = Path(dir_salida or res.cfg.salida.dir)
    out = out if out.is_absolute() else RAIZ / out
    out.mkdir(parents=True, exist_ok=True)
    res.tabla().to_csv(out / "alertas.csv", index=False)
    res.tabla(solo_principales=True).to_csv(out / "alertas_principales.csv", index=False)
    if res.metricas:
        m = {k: v for k, v in res.metricas.items() if not k.startswith("_")}
        (out / "metricas.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
        (out / "metricas.txt").write_text(evaluate.resumen_texto(res.metricas) + "\n", encoding="utf-8")
        res.metricas["_alertas"][["alerta_id", "resultado", "evento_id"]].to_csv(out / "evaluacion_alertas.csv", index=False)
        res.metricas["_eventos"].to_csv(out / "evaluacion_eventos.csv", index=False)
    efectos = pd.DataFrame(res.aj_v.betas).T
    efectos.index.name = "canal"
    efectos.to_csv(out / "efectos_calendario.csv")
    return out
