"""Cómo de bien aprende el modelo nuestra definición de anomalía: validación temporal.

Protocolo (`vigia evaluar`):
1. Definición: la regla de `reto.alertas_historicas` etiqueta cada restaurante · canal · día como anomalía o no.
2. Partición temporal. Entrenamiento: todo hasta el 30/09/2025. Test: el último año (01/10/2025–30/09/2026),
   que el modelo no ve nunca.
3. Se mide en el test cuánto de lo que la definición llama anomalía detecta el modelo (precisión, recall, F1,
   precision@100 y acierto por canal y por tipo), y qué variables usa.
4. Como referencia, la regla sencilla del README (mismo día de las 4 semanas anteriores, ±50 %) frente a la
   misma definición.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import reto


def regla_sencilla(D: reto.Datos, desviacion: float = 0.5) -> pd.DataFrame:
    """Referencia del README: media del mismo día de la semana de las 4 semanas anteriores y desviación grande."""
    V = D.V
    T, S = V.shape
    prev = np.stack([np.vstack([np.full((7 * k, S), np.nan), V[:-7 * k]]) for k in range(1, 5)])
    with np.errstate(all="ignore"):
        esp = np.nanmean(prev, axis=0)
        r = V / esp - 1
    cand = ~np.isnan(V) & (np.abs(np.nan_to_num(r)) >= desviacion) & (np.sum(~np.isnan(prev), axis=0) >= 2)
    t, j = np.nonzero(cand)
    s = D.series.iloc[j]
    return pd.DataFrame({"restaurante_id": s.restaurante_id.values, "canal": s.canal.values,
                         "fecha": D.fechas[t].strftime("%Y-%m-%d"), "tipo": np.where(r[t, j] < 0, "caida", "subida"),
                         "score": np.abs(r[t, j])}).sort_values("score", ascending=False).reset_index(drop=True)


def wape(D: reto.Datos, res: reto.Resultado) -> dict:
    """Error de la venta esperada en días con ventas no explicados, por canal (en %)."""
    out = {}
    ok = ~np.isnan(D.V) & ~res.explicado & np.isfinite(res.esperado_v)
    for c in reto.CANALES:
        m = ok & (D.series.canal.values == c)[None, :]
        out[c] = round(float(np.abs(D.V[m] - res.esperado_v[m]).sum() / D.V[m].sum() * 100), 2)
    m = ok
    out["total"] = round(float(np.abs(D.V[m] - res.esperado_v[m]).sum() / D.V[m].sum() * 100), 2)
    return out


def a_n(alertas: pd.DataFrame, D: reto.Datos, etiq: pd.DataFrame, ns=(1000, 2000, 4000, 8000)) -> dict:
    return {n: reto.puntuar(alertas.head(n), D, etiq) for n in ns}


def sospechosos(D: reto.Datos, alertas: pd.DataFrame) -> dict:
    a = alertas.copy()
    f = pd.to_datetime(a.fecha)
    por_fecha = a.groupby("fecha").size().sort_values(ascending=False)
    clave = set(zip(a.restaurante_id, a.canal, f))
    repite = 0
    for r, c, d in clave:
        if any((r, c, d - pd.Timedelta(days=k)) in clave for k in range(361, 369)):
            repite += 1
    return {"alertas": len(a), "caidas": int((a.tipo == "caida").sum()), "subidas": int((a.tipo == "subida").sum()),
            "fechas_con_mas_alertas": {k: int(v) for k, v in por_fecha.head(10).items()},
            "por_dia_semana": {d: int(n) for d, n in zip(["lun", "mar", "mié", "jue", "vie", "sáb", "dom"],
                                                         np.bincount(f.dt.dayofweek, minlength=7))},
            "por_mes": {int(m): int(n) for m, n in f.dt.month.value_counts().sort_index().items()},
            "por_canal": {k: int(v) for k, v in a.canal.value_counts().items()},
            "se_repiten_un_anio_antes_pct": round(100 * repite / max(len(clave), 1), 1)}


CORTE_TEST = "2025-10-01"


def _prf(pred: np.ndarray, y: np.ndarray) -> dict:
    tp = int((pred & y).sum())
    p, r = tp / max(int(pred.sum()), 1), tp / max(int(y.sum()), 1)
    return {"alertas": int(pred.sum()), "anomalias": int(y.sum()), "aciertos": tp, "precision": round(p, 4),
            "recall": round(r, 4), "f1": round(2 * p * r / max(p + r, 1e-9), 4)}


def _claves(a: pd.DataFrame) -> set:
    return set(zip(a.restaurante_id, a.canal, a.fecha))


def sensibilidad(D: reto.Datos, res: reto.Resultado | None = None,
                 umbrales_z=(3.0, 3.5, 4.0, 4.5, 5.0, 5.5), bandas=(0.3, 0.4, 0.5, 0.6, 0.7)) -> dict:
    """Cómo cambian las alertas al mover los dos umbrales de la definición (sin etiquetas).

    - error típico de un día normal frente a lo esperado (para situar la banda de materialidad);
    - frecuencia con que un día normal supera cada umbral de variabilidad, frente a lo que daría el azar puro
      (distribución normal), para situar el umbral estadístico;
    - para cada valor: alertas, candidatos que caen en días de evento general y alertas que se mantienen
      respecto al valor anterior.
    """
    from math import erfc, sqrt
    res = res or reto.referencia_historica(D)
    hay = ~np.isnan(D.V)
    normal = hay & ~res.explicado
    with np.errstate(all="ignore"):
        lv = np.log(D.V / res.esperado_v)
        lk = np.log(D.K / res.esperado_k)
    ok = normal & np.isfinite(lv)
    dev = np.abs(np.expm1(lv[ok]))
    inf = {"dia_normal": {"desviacion_mediana_pct": round(float(np.median(dev)) * 100, 1),
                          "desviacion_media_pct": round(float(np.mean(np.clip(dev, 0, 5))) * 100, 1),
                          "p90_pct": round(float(np.percentile(dev, 90)) * 100, 1),
                          "dias": int(ok.sum())}}
    with np.errstate(all="ignore"):
        zmax = np.fmax(np.abs(res.zv), np.abs(res.zk))
    zn = zmax[normal & np.isfinite(zmax)]
    inf["frecuencia_z"] = {str(z): {"real_1_de": int(round(len(zn) / max(int((zn > z).sum()), 1))),
                                   "azar_1_de": int(round(1 / (1 - (1 - erfc(z / sqrt(2))) ** 2))),
                                   "dias_reales": int((zn > z).sum())} for z in umbrales_z}

    def barrido(param, valores):
        filas, previo = [], None
        for v in valores:
            kw = {"umbral_z": v} if param == "z" else {"banda": (float(np.exp(-v)), float(np.exp(v)))}
            a = reto.alertas_historicas(res, **kw)
            u = kw.get("umbral_z", reto.UMBRAL_Z)
            b = kw.get("banda", (float(np.exp(-reto.BANDA_LOG)), float(np.exp(reto.BANDA_LOG))))
            with np.errstate(all="ignore"):
                cand = normal & ((((D.V / res.esperado_v) < b[0]) | ((D.V / res.esperado_v) > b[1])) & (np.abs(res.zv) > u)
                                 | (((D.K / res.esperado_k) < b[0]) | ((D.K / res.esperado_k) > b[1])) & (np.abs(res.zk) > u))
            n_cand = int(cand.sum())
            k = _claves(a)
            fila = {"valor": v, "alertas": len(a), "candidatos": n_cand,
                    "en_eventos_generales_pct": round(100 * (n_cand - len(a)) / max(n_cand, 1), 1)}
            if previo is not None:
                fila["se_mantienen_pct"] = round(100 * len(k & previo) / max(len(previo), 1), 1)
                fila["nuevas"] = len(k - previo)
            filas.append(fila)
            previo = k
        return filas

    inf["umbral_variabilidad"] = barrido("z", umbrales_z)
    inf["banda_log"] = barrido("banda", bandas)
    return inf


def resumen_sensibilidad(s: dict) -> str:
    d = s["dia_normal"]
    L = ["ANÁLISIS DE SENSIBILIDAD DE LA DEFINICIÓN (sin etiquetas)", "",
         f"Un día normal se aparta de lo esperado una mediana del {d['desviacion_mediana_pct']} % "
         f"(media {d['desviacion_media_pct']} %, el 90 % de los días menos del {d['p90_pct']} %; {d['dias']:,} días)", "",
         "Con qué frecuencia un día normal supera cada umbral de variabilidad (real frente a azar puro):"]
    for z, v in s["frecuencia_z"].items():
        L.append(f"   > {z}: 1 de cada {v['real_1_de']:,} días ({v['dias_reales']:,} días) · por azar: 1 de cada {v['azar_1_de']:,}")
    for nombre, clave, fmt in (("Umbral de variabilidad (banda fija ±0,5)", "umbral_variabilidad", "×{}"),
                               (f"Banda logarítmica (umbral de variabilidad fijo ×{reto.UMBRAL_Z:g})", "banda_log", "±{}")):
        L += ["", nombre + ":"]
        for f in s[clave]:
            extra = f" · se mantienen {f['se_mantienen_pct']} % de las anteriores · {f['nuevas']:,} nuevas" if "nuevas" in f else ""
            L.append(f"   {fmt.format(f['valor']):>6}: {f['alertas']:,} alertas · {f['en_eventos_generales_pct']} % de los "
                     f"candidatos caen en eventos generales{extra}")
    return "\n".join(L)


def evaluar(directorio: str | Path, salida: str | Path = "outputs", arboles: int = 300, umbral: float = 0.5,
            verbose: bool = True) -> dict:
    """Entrena el clasificador hasta el corte y mide en el último año frente a la definición."""
    from . import clasificador as C
    log = print if verbose else (lambda *a, **k: None)
    D = reto.cargar(directorio)
    corte = int(np.searchsorted(D.fechas, pd.Timestamp(CORTE_TEST)))
    log(f"Entrenamiento: {D.fechas[0]:%d/%m/%Y}–{D.fechas[corte - 1]:%d/%m/%Y} · test: {D.fechas[corte]:%d/%m/%Y}–{D.fechas[-1]:%d/%m/%Y}")
    X, t, j, signo, ref = C.variables(D)
    y = C.etiquetas(D, ref, t, j).astype(bool)
    tr, te = t < corte, t >= corte
    log(f"Entrenando XGBoost: {int(tr.sum()):,} días ({int(y[tr].sum()):,} anomalías según la definición)…")
    m = C._modelo(0, arboles)
    m.fit(X[tr], y[tr].astype(int))
    p = m.predict_proba(X[te])[:, 1]
    yt, pred = y[te], p >= umbral
    inf = {"corte": CORTE_TEST, "umbral": umbral, "dias_test": int(te.sum()),
           "modelo": _prf(pred, yt)}
    orden = np.argsort(-p, kind="stable")
    inf["modelo"]["precision@100"] = round(float(yt[orden[:100]].mean()), 3)
    canal = D.series.canal.values[j[te]]
    inf["por_canal"] = {c: _prf(pred[canal == c], yt[canal == c]) for c in np.unique(canal)}
    caida = signo[te] < 0
    inf["por_tipo"] = {"caida": _prf(pred & caida, yt & caida), "subida": _prf(pred & ~caida, yt & ~caida)}
    # Curva: qué pasa si somos más o menos exigentes con la probabilidad
    inf["curva"] = {str(u): _prf(p >= u, yt) for u in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)}
    # Referencia: regla sencilla del README frente a la misma definición
    rs = regla_sencilla(D)
    sid = {s_: k for k, s_ in enumerate(D.series.serie_id)}
    fid = {f.strftime("%Y-%m-%d"): k for k, f in enumerate(D.fechas)}
    R = np.zeros((D.T, D.S), bool)
    R[[fid[f] for f in rs.fecha], [sid[f"{r}|{c}"] for r, c in zip(rs.restaurante_id, rs.canal)]] = True
    inf["regla_readme"] = _prf(R[t[te], j[te]], yt)
    inf["importancia"] = C.importancia({"modelos": [m]}).head(15).to_dict("records")
    inf["sensibilidad"] = sensibilidad(D, ref)
    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    (out / "evaluacion.json").write_text(json.dumps(inf, ensure_ascii=False, indent=2), encoding="utf-8")
    texto = resumen(inf) + "\n\n" + resumen_sensibilidad(inf["sensibilidad"])
    (out / "evaluacion.txt").write_text(texto, encoding="utf-8")
    log(texto)
    return inf


def resumen(inf: dict) -> str:
    m = inf["modelo"]
    L = ["VALIDACIÓN TEMPORAL: ¿APRENDE EL MODELO NUESTRA DEFINICIÓN DE ANOMALÍA?", "",
         f"Entrenamiento hasta {inf['corte']} · test: el último año ({inf['dias_test']:,} días candidatos, "
         f"{m['anomalias']:,} anomalías según la definición)", "",
         f"XGBoost (probabilidad ≥ {inf['umbral']}): F1 {m['f1']:.3f} · precisión {m['precision']:.3f} · "
         f"recall {m['recall']:.3f} · precision@100 {m['precision@100']:.2f} · {m['alertas']:,} alertas",
         "   por canal: " + " · ".join(f"{c} F1 {v['f1']:.3f}" for c, v in inf["por_canal"].items()),
         "   por tipo:  " + " · ".join(f"{c} F1 {v['f1']:.3f}" for c, v in inf["por_tipo"].items()),
         "   según lo exigentes que seamos: " + " · ".join(f"≥{u}: P {v['precision']:.2f} R {v['recall']:.2f}"
                                                         for u, v in inf["curva"].items()),
         "", f"Regla sencilla del README frente a la misma definición: F1 {inf['regla_readme']['f1']:.3f} "
             f"(precisión {inf['regla_readme']['precision']:.3f}, recall {inf['regla_readme']['recall']:.3f})",
         "", "Variables que más pesan en el modelo:"]
    for r in inf["importancia"][:10]:
        L.append(f"   {r['importancia'] * 100:5.1f} %  {r['nombre']}")
    return "\n".join(L)
