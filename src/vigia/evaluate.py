"""Evaluación contra etiquetas: F1, precision@K, recall@K y anticipación.

Se evalúa a nivel de EVENTO (lo que importa a negocio: "¿me avisaste de esto?") y, además,
a nivel de celda restaurante·día para las anomalías puntuales, por si el jurado puntúa así.

Emparejamiento alerta <-> evento etiquetado:
  · mismo restaurante y canal compatible (un evento de todos los canales admite alerta de canal o total;
    un evento de canal admite alerta de ese canal o del total del restaurante);
  · puntual   <-> puntual: solapan con ±tolerancia de días;
  · cambio    <-> cambio (nivel/tendencia): la alerta empieza entre 7 días antes y `ventana_cambio_dias` después;
  · mercado   <-> mercado: mismo país y fechas.
Una alerta que toca un evento real pero de otra familia (p. ej. día atípico al inicio de un cambio de nivel,
o la "vuelta a niveles previos" tras un cambio temporal) se cuenta como NEUTRA: ni acierto ni falso positivo.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import Cfg

CAMBIOS = ("cambio_nivel", "cambio_tendencia")


def _compatible_canal(canal_ev: str, canal_al: str) -> bool:
    return canal_ev == "TODOS" or canal_al == "Todos los canales" or canal_ev == canal_al


def emparejar(alertas: pd.DataFrame, etiquetas: pd.DataFrame, cfg: Cfg) -> tuple[pd.DataFrame, pd.DataFrame]:
    ev_cfg = cfg.evaluacion
    tol = pd.Timedelta(days=int(ev_cfg.tolerancia_dias_puntual))
    vent = pd.Timedelta(days=int(ev_cfg.ventana_cambio_dias))
    al = alertas.copy()
    et = etiquetas.copy()
    al["resultado"], al["evento_id"] = "FP", ""
    et["detectado"], et["alerta_id"], et["retraso_dias"], et["tipo_detectado"] = False, "", np.nan, ""

    por_rest = {k: g for k, g in et.groupby("restaurante_id")}
    mercado = et[et.tipo == "mercado"]
    for i, a in al.iterrows():
        if a.tipo_alerta == "mercado":
            c = mercado[(mercado.pais == a.pais) & (mercado.fecha_inicio <= a.fecha_fin + tol) & (mercado.fecha_fin >= a.fecha_inicio - tol)]
            if len(c):
                al.loc[i, ["resultado", "evento_id"]] = ["TP", c.evento_id.iloc[0]]
                et.loc[c.index, ["detectado", "alerta_id", "tipo_detectado"]] = [True, a.alerta_id, "mercado"]
            continue
        cand = por_rest.get(a.restaurante_id)
        if cand is None:
            continue
        cand = cand[[_compatible_canal(c, a.canal) for c in cand.canal]]
        neutra = False
        acierto = None
        for k, e in cand.iterrows():
            if a.tipo_alerta == "puntual" and e.tipo == "puntual":
                if e.fecha_inicio <= a.fecha_fin + tol and e.fecha_fin >= a.fecha_inicio - tol:
                    acierto = (k, e)
                    break
            elif a.tipo_alerta in CAMBIOS and e.tipo in CAMBIOS:
                if e.fecha_inicio - pd.Timedelta(days=7) <= a.fecha_inicio <= e.fecha_inicio + vent:
                    acierto = (k, e)
                    break
                if a.fecha_inicio <= e.fecha_fin and a.fecha_fin >= e.fecha_inicio:
                    neutra = True
            elif a.tipo_alerta == "recuperacion" and e.tipo in CAMBIOS:
                if e.fecha_inicio <= a.fecha_inicio <= e.fecha_fin + pd.Timedelta(days=60):
                    neutra = True
            elif e.tipo in CAMBIOS and a.tipo_alerta == "puntual":
                if e.fecha_inicio - tol <= a.fecha_inicio <= e.fecha_fin + tol:
                    neutra = True
            elif e.tipo == "puntual" and a.tipo_alerta in CAMBIOS + ("recuperacion",):
                if e.fecha_inicio <= a.fecha_fin and e.fecha_fin >= a.fecha_inicio and a.dias <= 10:
                    neutra = True
        if acierto is not None:
            k, e = acierto
            al.loc[i, ["resultado", "evento_id"]] = ["TP", e.evento_id]
            if not et.loc[k, "detectado"]:
                et.loc[k, ["detectado", "alerta_id", "tipo_detectado"]] = [True, a.alerta_id, a.tipo_alerta]
                if e.tipo in CAMBIOS:
                    et.loc[k, "retraso_dias"] = (a.fecha_deteccion - e.fecha_inicio).days
        elif neutra:
            al.loc[i, "resultado"] = "neutra"
    return al, et


def _prf(tp_al: int, fp: int, det: int, n_ev: int) -> dict:
    p = tp_al / (tp_al + fp) if tp_al + fp else 0.0
    r = det / n_ev if n_ev else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def evaluar(alertas: pd.DataFrame, etiquetas: pd.DataFrame, cfg: Cfg, solo_principales: bool = True) -> dict:
    """Métricas globales, por tipo y por top-K. `solo_principales`: evalúa lo que ve negocio (sin alertas agrupadas)."""
    base = alertas[alertas.agrupada_en == ""] if solo_principales and "agrupada_en" in alertas else alertas
    al, et = emparejar(base, etiquetas, cfg)
    tp, fp = int((al.resultado == "TP").sum()), int((al.resultado == "FP").sum())
    res = {"n_alertas": len(al), "n_eventos": len(et), "aciertos": tp, "falsos_positivos": fp,
           "neutras": int((al.resultado == "neutra").sum()), "eventos_detectados": int(et.detectado.sum())}
    res["global"] = _prf(tp, fp, int(et.detectado.sum()), len(et))

    res["por_tipo_evento"] = {}
    for tipo, g in et.groupby("tipo"):
        fam = al[al.tipo_alerta.isin(CAMBIOS)] if tipo in CAMBIOS else al[al.tipo_alerta == tipo]
        d = {"eventos": len(g), "detectados": int(g.detectado.sum()), "recall": round(float(g.detectado.mean()), 3)}
        if tipo in CAMBIOS:
            ret = g.retraso_dias.dropna()
            if len(ret):
                d["retraso_mediano_dias"] = float(ret.median())
                d["retraso_p90_dias"] = float(ret.quantile(0.9))
            ok = g[g.detectado]
            d["tipo_bien_clasificado"] = round(float((ok.tipo_detectado == tipo).mean()), 3) if len(ok) else None
        res["por_tipo_evento"][tipo] = d
    res["por_familia"] = {}
    for nombre, tipos_al, tipos_ev in (("puntual", ["puntual"], ["puntual"]), ("cambios", list(CAMBIOS), list(CAMBIOS)),
                                       ("mercado", ["mercado"], ["mercado"])):
        a_, e_ = al[al.tipo_alerta.isin(tipos_al)], et[et.tipo.isin(tipos_ev)]
        res["por_familia"][nombre] = _prf(int((a_.resultado == "TP").sum()), int((a_.resultado == "FP").sum()),
                                          int(e_.detectado.sum()), len(e_))

    # Top-K por prioridad (¿lo primero que mira negocio es real?)
    orden = al[al.resultado != "neutra"].sort_values("score", ascending=False)
    res["top_k"] = {}
    for k in cfg.evaluacion.k_list:
        top = orden.head(int(k))
        if len(top) == 0:
            continue
        res["top_k"][int(k)] = {"precision_at_k": round(float((top.resultado == "TP").mean()), 3),
                                "recall_at_k": round(top[top.resultado == "TP"].evento_id.nunique() / max(len(et), 1), 3)}

    # Celda restaurante·día para puntuales
    def celdas(df, c_ini, c_fin):
        s = set()
        for r in df.itertuples():
            for f in pd.date_range(getattr(r, c_ini), getattr(r, c_fin)):
                s.add((r.restaurante_id, f))
        return s
    real = celdas(et[et.tipo == "puntual"], "fecha_inicio", "fecha_fin")
    pred = celdas(al[al.tipo_alerta == "puntual"], "fecha_inicio", "fecha_fin")
    neutras = celdas(al[(al.tipo_alerta == "puntual") & (al.resultado == "neutra")], "fecha_inicio", "fecha_fin")
    pred_eval = pred - (neutras - real)
    tpc = len(real & pred_eval)
    p = tpc / len(pred_eval) if pred_eval else 0.0
    r = tpc / len(real) if real else 0.0
    res["celda_restaurante_dia_puntual"] = {"precision": round(p, 3), "recall": round(r, 3),
                                           "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}
    res["_alertas"], res["_eventos"] = al, et
    return res


def resumen_texto(res: dict) -> str:
    g = res["global"]
    lin = [f"Eventos etiquetados: {res['n_eventos']} · Alertas principales: {res['n_alertas']} "
           f"(aciertos {res['aciertos']}, falsos positivos {res['falsos_positivos']}, neutras {res['neutras']})",
           f"GLOBAL (evento)   precision {g['precision']:.3f} · recall {g['recall']:.3f} · F1 {g['f1']:.3f}"]
    for fam, m in res["por_familia"].items():
        lin.append(f"  {fam:<9} precision {m['precision']:.3f} · recall {m['recall']:.3f} · F1 {m['f1']:.3f}")
    for tipo, d in res["por_tipo_evento"].items():
        extra = ""
        if "retraso_mediano_dias" in d:
            extra = f" · aviso a los {d['retraso_mediano_dias']:.0f} días (mediana), p90 {d['retraso_p90_dias']:.0f}"
            if d.get("tipo_bien_clasificado") is not None:
                extra += f" · tipo bien clasificado {d['tipo_bien_clasificado']:.0%}"
        lin.append(f"  {tipo:<17} {d['detectados']}/{d['eventos']} detectados (recall {d['recall']:.3f}){extra}")
    for k, m in res["top_k"].items():
        lin.append(f"  top-{k:<4} precision@K {m['precision_at_k']:.3f} · recall@K {m['recall_at_k']:.3f}")
    c = res["celda_restaurante_dia_puntual"]
    lin.append(f"Celda restaurante·día (puntuales): precision {c['precision']:.3f} · recall {c['recall']:.3f} · F1 {c['f1']:.3f}")
    return "\n".join(lin)


# ------------------------------------------------------------------ métricas del reto (una fila por restaurante · canal · día)
CLAVE = ["restaurante_id", "canal", "fecha"]


def _normalizar(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["restaurante_id"] = out["restaurante_id"].astype(str)
    out["canal"] = out["canal"].astype(str)
    out["fecha"] = pd.to_datetime(out["fecha"]).dt.strftime("%Y-%m-%d")
    out["tipo"] = out["tipo"].astype(str)
    return out


def metricas_reto(alertas: pd.DataFrame, clave: pd.DataFrame, neutros: pd.DataFrame | None = None) -> dict:
    """Métricas del enunciado. `alertas`: restaurante_id, canal, fecha, tipo y, opcional, score (sin score vale 0).
    `clave`: restaurante_id, canal, fecha, tipo y, opcional, impacto_eur. `neutros`: celdas (restaurante_id, canal,
    fecha) que no cuentan: una alerta en ellas ni suma ni resta.

    - Acierto: restaurante, canal y día exactos **y** el mismo tipo (caída o subida).
    - F1 (con tipo), la métrica principal; F1 detección: lo mismo sin mirar el tipo.
    - precision@100: aciertos entre las 100 alertas de más score, **dividido siempre entre 100**. A igual score
      desempata el orden de las filas.
    - Recall por impacto: Σ |impacto €| de las anomalías acertadas / Σ |impacto €| de todas.
    """
    a, k = _normalizar(alertas), _normalizar(clave)
    a["_orden"] = np.arange(len(a))
    if neutros is not None and len(neutros):
        n = neutros.copy()
        n["fecha"] = pd.to_datetime(n["fecha"]).dt.strftime("%Y-%m-%d")
        fuera = set(map(tuple, n[CLAVE].astype(str).values))
        a = a[[tuple(x) not in fuera for x in a[CLAVE].values]]
    tipo_clave = {tuple(x[:3]): x[3] for x in k[CLAVE + ["tipo"]].values}
    celda = [tuple(x) for x in a[CLAVE].values]
    a["_detecta"] = [c in tipo_clave for c in celda]
    a["_acierta"] = [tipo_clave.get(c) == t for c, t in zip(celda, a["tipo"])]
    n_a, n_k = len(a), len(k)

    def f1(p: float, r: float) -> float:
        return 2 * p * r / (p + r) if p + r else 0.0

    aciertos, detectadas = int(a._acierta.sum()), int(a._detecta.sum())
    p, r = (aciertos / n_a if n_a else 0.0), (aciertos / n_k if n_k else 0.0)
    pd_, rd = (detectadas / n_a if n_a else 0.0), (detectadas / n_k if n_k else 0.0)
    score = a["score"] if "score" in a else pd.Series(0.0, index=a.index)
    top = a.assign(_s=pd.to_numeric(score, errors="coerce").fillna(0)).sort_values(["_s", "_orden"],
                                                                                    ascending=[False, True]).head(100)
    acertadas = {c for c, ok in zip(celda, a._acierta) if ok}
    imp = k["impacto_eur"].abs() if "impacto_eur" in k else pd.Series(1.0, index=k.index)
    total_imp = float(imp.sum())
    imp_ok = float(imp[[tuple(x) in acertadas for x in k[CLAVE].values]].sum())
    return {"alertas": n_a, "anomalias": n_k, "aciertos": aciertos, "precision": p, "recall": r, "f1": f1(p, r),
            "f1_deteccion": f1(pd_, rd), "precision_100": int(top._acierta.sum()) / 100,
            "recall_impacto": imp_ok / total_imp if total_imp else 0.0}
