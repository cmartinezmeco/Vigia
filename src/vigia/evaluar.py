"""Cómo de bueno es el detector, sin etiquetas.

1. Calidad de la venta esperada en los días normales (WAPE por canal): cuanto menor, más fina es la detección.
2. Anomalías inyectadas: se meten caídas y subidas artificiales en las series reales y se mide qué parte se
   encuentra y con qué precisión, a igualdad de número de alertas. Las anomalías reales de los datos cuentan como
   falsos positivos, así que la precisión que sale es un mínimo (la real es mayor).
3. Comparación con la regla sencilla del README (mismo día de la semana de las 4 semanas anteriores).
4. Revisión de sospechosos: fechas con muchas alertas, repetición en el mismo periodo del año anterior y reparto
   por día de la semana y por mes.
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


def evaluar(directorio: str | Path, salida: str | Path = "outputs", usar_modelo: bool = True, n_inyectadas: int = 2500,
            semilla: int = 1, umbral_z: float = 5.0, verbose: bool = True) -> dict:
    def log(m):
        if verbose:
            print(m, flush=True)

    D = reto.cargar(directorio)
    base = reto.referencia(D)
    informe = {"datos": {"series": D.S, "dias": D.T, "dias_con_ventas": int((~np.isnan(D.V)).sum()),
                         "dias_explicados_pct": round(float((base.explicado & ~np.isnan(D.V)).sum()
                                                            / (~np.isnan(D.V)).sum() * 100), 1)}}

    # 2 y 3: anomalías inyectadas sobre una copia de los datos reales
    D2, et = reto.inyectar(D, n=n_inyectadas, semilla=semilla, excluir=base.explicado)
    log(f"Anomalías inyectadas: {len(et):,} días")
    b2 = reto.referencia(D2)
    metodos = {"regla_readme": regla_sencilla(D2), "estadistico": reto.alertas(b2, umbral_z=2.5)}
    resultados = {"estadistico": b2}
    if usar_modelo:
        from . import modelo
        log("Entrenando XGBoost sobre los datos con anomalías inyectadas…")
        E = modelo.esperado_xgb(D2, b2)
        lb = {"ventas": np.log1p(b2.esperado_v) - b2.mercado_v, "tickets": np.log1p(b2.esperado_k) - b2.mercado_k}
        h = reto.referencia(D2, esperado_log={k: 0.5 * E[k] + 0.5 * lb[k] for k in ("ventas", "tickets")})
        x = reto.referencia(D2, esperado_log=E)
        metodos["xgboost"] = reto.alertas(x, umbral_z=2.5)
        metodos["hibrido"] = reto.alertas(h, umbral_z=2.5)
        resultados.update({"xgboost": x, "hibrido": h})
    informe["inyectadas"] = {m: {str(n): {k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}
                                 for n, s in a_n(al, D2, et).items()} for m, al in metodos.items()}
    final = "hibrido" if usar_modelo else "estadistico"
    con_umbral = reto.alertas(resultados[final], umbral_z=umbral_z)
    informe["inyectadas_umbral_actual"] = {k: round(v, 3) if isinstance(v, float) else v
                                           for k, v in reto.puntuar(con_umbral, D2, et).items()}
    # 1: calidad de la venta esperada (sobre los datos reales, sin inyección)
    informe["wape_pct"] = {m: wape(D2, r) for m, r in resultados.items()}
    # 4: revisión de las alertas reales
    real = reto.ejecutar(directorio, salida, usar_modelo=usar_modelo, umbral_z=umbral_z, verbose=False)
    informe["sospechosos"] = sospechosos(D, real["alertas"])

    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    (out / "evaluacion.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    texto = resumen(informe)
    (out / "evaluacion.txt").write_text(texto, encoding="utf-8")
    log(texto)
    return informe


def resumen(inf: dict) -> str:
    L = ["EVALUACIÓN DEL DETECTOR (sin etiquetas)", ""]
    d = inf["datos"]
    L.append(f"Datos: {d['series']} series · {d['dias_con_ventas']:,} días con ventas · "
             f"{d['dias_explicados_pct']} % explicados (no pueden ser anomalía)")
    L += ["", "1) Error de la venta esperada en días normales (WAPE, menor es mejor)"]
    for m, w in inf["wape_pct"].items():
        L.append(f"   {m:12s} total {w['total']:5.1f} %  · sala {w['sala']:5.1f} % · domicilio {w['domicilio']:5.1f} % · autoking {w['autoking']:5.1f} %")
    L += ["", "2) Anomalías inyectadas: aciertos con el mismo número de alertas (F1 · precisión · recall)",
          "   (la precisión es un mínimo: las anomalías reales de los datos cuentan como fallo)"]
    for m, porn in inf["inyectadas"].items():
        celdas = [f"N={n}: {s['f1']:.3f} · {s['precision']:.2f} · {s['recall']:.2f}" for n, s in porn.items()]
        L.append(f"   {m:12s} " + "   ".join(celdas))
    u = inf["inyectadas_umbral_actual"]
    L.append(f"   Con el umbral actual: {u['alertas']:,} alertas · F1 {u['f1']:.3f} · precisión {u['precision']:.2f} · recall {u['recall']:.2f}")
    s = inf["sospechosos"]
    L += ["", f"3) Alertas reales: {s['alertas']:,} ({s['caidas']:,} caídas, {s['subidas']:,} subidas)",
          f"   Por canal: {s['por_canal']}",
          f"   Por día de la semana: {s['por_dia_semana']}",
          f"   Por mes: {s['por_mes']}",
          f"   Fechas con más alertas: {s['fechas_con_mas_alertas']}",
          f"   Alertas que se repiten el mismo día un año antes (±4 días): {s['se_repiten_un_anio_antes_pct']} %"]
    return "\n".join(L)
