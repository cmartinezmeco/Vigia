"""Panel de alertas en un único HTML autocontenido (sin servidor): ranking, detalle y gráfico por alerta."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAIZ
from .pipeline import Resultado, serie_alerta

PLANTILLA = Path(__file__).with_name("plantilla_panel.html")

CAMPOS = ["alerta_id", "prioridad", "score", "restaurante", "marca", "pais", "provincia", "canal", "tipo_alerta",
          "tipo_negocio", "direccion", "fecha_inicio", "fecha_fin", "dias", "estado", "real_eur", "esperado_eur",
          "desviacion_pct", "impacto_eur", "desviacion_actual_pct", "impacto_proyectado_4s_eur", "palanca",
          "tickets_pct", "ticket_medio_pct", "comparables_pct", "confianza", "confianza_motivo", "severidad",
          "persistencia", "comp_impacto", "alertas_previas_12m", "canales_afectados", "titulo", "explicacion",
          "recomendacion"]


def _limpio(v):
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 3)
    return v


def _redondear(x: np.ndarray) -> list:
    return [None if not np.isfinite(v) else int(round(float(v))) for v in x]


def datos_panel(res: Resultado, top: int | None = None) -> dict:
    top = int(top or res.cfg.salida.top_dashboard)
    al = res.alertas[res.alertas.agrupada_en == ""].sort_values("score", ascending=False)
    # Se priorizan las más recientes y las de mayor prioridad para no inflar el fichero
    recientes = al[al.fecha_fin >= res.panel.fechas[-1] - pd.Timedelta(days=90)]
    sel = pd.concat([recientes, al]).drop_duplicates("alerta_id").head(top)
    alertas = []
    for a in sel.to_dict("records"):
        s = serie_alerta(res, a, margen=63)
        en = np.where(s.en_alerta.values)[0]
        item = {c: _limpio(a.get(c)) for c in CAMPOS}
        item["serie"] = {"f0": s.fecha.iloc[0].strftime("%Y-%m-%d"), "r": _redondear(s.real.values),
                         "e": _redondear(s.esperado.values), "lo": _redondear(s.banda_inf.values),
                         "hi": _redondear(s.banda_sup.values), "a0": int(en.min()), "a1": int(en.max())}
        alertas.append(item)
    metricas = None
    if res.metricas:
        metricas = {k: v for k, v in res.metricas.items() if not k.startswith("_")}
    sinteticos = "sintetico" in str(res.cfg.datos.dir).lower()
    return {
        "generado": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "desde": res.panel.fechas[0].strftime("%Y-%m-%d"), "hasta": res.panel.fechas[-1].strftime("%Y-%m-%d"),
        "n_restaurantes": int(res.panel.series.restaurante_id.nunique()), "n_series": int(res.panel.S),
        "n_alertas_total": int(len(al)), "sinteticos": sinteticos, "alertas": alertas, "metricas": metricas,
    }


def generar_panel(res: Resultado, ruta: str | Path | None = None) -> Path:
    ruta = Path(ruta or Path(res.cfg.salida.dir) / "panel_alertas.html")
    ruta = ruta if ruta.is_absolute() else RAIZ / ruta
    ruta.parent.mkdir(parents=True, exist_ok=True)
    carga = json.dumps(datos_panel(res), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = PLANTILLA.read_text(encoding="utf-8").replace("/*__DATOS__*/null", carga)
    ruta.write_text(html, encoding="utf-8")
    return ruta
