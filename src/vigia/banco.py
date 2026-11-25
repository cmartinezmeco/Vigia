"""Banco de pruebas: medir sin etiquetas con anomalías que metemos nosotros en los datos reales.

    vigia banco --semilla 7          # misma semilla, mismo resultado (salidas en outputs/rbe/, fuera de git)

1. **Anomalías inyectadas**: caídas y subidas de tres tamaños, en ventas, en tickets o en ambos, de 1 a 4 días,
   en días normales (ni explicados ni de canales pequeños). Son la «clave» del banco.
2. **Trampas**, que no deben dar alerta: una bajada compartida por toda una comunidad, festivos de la provincia
   con ventas raras, canales muy pequeños y una deriva lenta.
3. Se mide con las métricas del enunciado (`evaluate.metricas_reto`) el detector de `reto.py` y una regla sencilla
   de comparación (mediana del mismo día de la semana y umbral fijo), y el recall por canal, tamaño, tipo,
   métrica y duración.

Los datos reales ya tienen anomalías sin etiquetar: el detector las alerta y el banco las cuenta como fallos, así
que la precisión del banco sale **por debajo** de la verdadera. Por eso también se da la precisión sin contar las
alertas que el detector ya daba en los datos sin tocar («precision_sin_base»).
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from . import reto
from .config import RAIZ
from .evaluate import CLAVE, metricas_reto

TAMANOS = {   # cuánto se mueve el día: (caída: se queda en…, subida: se multiplica por…)
    "pequeña": ((0.60, 0.72), (1.40, 1.60)),
    "media": ((0.42, 0.60), (1.60, 2.10)),
    "grande": ((0.20, 0.42), (2.10, 3.00)),
}
METRICAS = ("ventas", "tickets", "ambas")
INICIO_RETO = pd.Timestamp("2023-08-05")


def _celdas_normales(D: reto.Datos, base: reto.Resultado, historia: int = 70) -> np.ndarray:
    """Días donde inyectar: con ventas, normales (ni explicados ni canal pequeño) y con histórico detrás."""
    ok = ~np.isnan(D.V) & ~base.explicado & (D.V > 300) & (D.K >= 40)
    ok[:historia] = False
    ok[D.fechas < INICIO_RETO] = False
    return ok


def inyectar(D: reto.Datos, base: reto.Resultado, semilla: int = 7, n: int = 600) -> tuple[reto.Datos, pd.DataFrame,
                                                                                              pd.DataFrame]:
    """Copia de los datos con `n` anomalías inyectadas y las trampas. Devuelve (datos, clave, trampas)."""
    rng = np.random.default_rng(semilla)
    V, K = D.V.copy(), D.K.copy()
    libre = _celdas_normales(D, base)
    usado = np.zeros_like(libre)
    T = D.T
    s = D.series

    # ---- trampas (primero, para que las anomalías no caigan encima)
    trampas = []

    def trampa(t, j, tipo):
        trampas.append((int(t), int(j), tipo))
        usado[t, j] = True

    # 1) bajada compartida por toda una comunidad (al menos 8 locales) un día normal
    com = s.comunidad_autonoma.fillna("").to_numpy()
    grandes = [c for c, n_ in pd.Series(s.restaurante_id.to_numpy()).groupby(com).nunique().items() if c and n_ >= 8]
    for c in rng.choice(sorted(grandes), size=min(3, len(grandes)), replace=False):
        cols = np.flatnonzero(com == c)
        utiles = cols[libre[:, cols].any(axis=0)]                  # sin los canales que nunca son normales
        dias = np.flatnonzero(libre[:, utiles].mean(axis=1) > 0.8) if len(utiles) else []
        if not len(dias):
            continue
        t = int(rng.choice(dias))
        for j in cols:
            if not np.isnan(V[t, j]):
                V[t, j] *= 0.45
                K[t, j] = max(1, round(K[t, j] * 0.5))
                trampa(t, j, "comunidad")
    # 2) festivos de la provincia con ventas muy raras (explicados: no son anomalía)
    fest = (D.cal["festivo"] > 0) & ~np.isnan(V) & (V > 300) & ~usado
    fest[D.fechas < INICIO_RETO] = False
    t_f, j_f = np.nonzero(fest)
    for e in rng.choice(len(t_f), size=min(80, len(t_f)), replace=False):
        t, j = t_f[e], j_f[e]
        f = rng.choice([0.35, 2.4])
        V[t, j] *= f
        K[t, j] = max(1, round(K[t, j] * f))
        trampa(t, j, "festivo")
    # 3) canales muy pequeños (menos de 150 € o 25 tickets esperados)
    peq = (base.esperado_v < 150) | (base.esperado_k < 25)
    peq &= ~np.isnan(V) & ~usado
    peq[D.fechas < INICIO_RETO] = False
    t_p, j_p = np.nonzero(peq)
    for e in rng.choice(len(t_p), size=min(80, len(t_p)), replace=False):
        t, j = t_p[e], j_p[e]
        f = rng.choice([0.25, 3.0])
        V[t, j] *= f
        K[t, j] = max(1, round(K[t, j] * f))
        trampa(t, j, "canal_pequeno")
    # 4) deriva lenta: una serie baja poco a poco un 30 % en 120 días y se queda ahí
    largo = min(120, T // 4)                                     # días que tarda en bajar (120 con datos reales)
    candidatas = np.flatnonzero(libre.sum(axis=0) > T // 3)
    for j in rng.choice(candidatas, size=min(5, len(candidatas)), replace=False):
        t0 = int(rng.integers(min(150, T // 3), T - largo - min(60, T // 6)))
        rampa = np.clip((np.arange(T) - t0) / largo, 0, 1)
        f = 1 - 0.30 * rampa
        V[:, j] *= f
        K[:, j] = np.where(np.isnan(K[:, j]), np.nan, np.maximum(1, np.round(K[:, j] * f)))
        for t in range(t0, min(T, t0 + largo + 60)):
            if not np.isnan(V[t, j]):
                trampa(t, j, "deriva_lenta")
        libre[max(0, t0 - 7):t0 + largo + 67, j] = False

    # ---- anomalías inyectadas
    clave = []
    libre &= ~usado
    t_i, j_i = np.nonzero(libre)
    for e in rng.permutation(len(t_i)):
        if len(clave) >= n:
            break
        t, j = int(t_i[e]), int(j_i[e])
        dur = int(rng.choice([1, 1, 1, 2, 3, 4]))
        if t + dur > T or not libre[t:t + dur, j].all() or usado[max(0, t - 7):t + dur + 7, j].any():
            continue
        tipo = str(rng.choice(["caida", "subida"]))
        tamano = str(rng.choice(list(TAMANOS)))
        metrica = str(rng.choice(METRICAS, p=[0.5, 0.2, 0.3]))
        lo, hi = TAMANOS[tamano][0 if tipo == "caida" else 1]
        f = float(rng.uniform(lo, hi))
        for dt in range(dur):
            tt = t + dt
            antes = V[tt, j]
            if metrica in ("ventas", "ambas"):
                V[tt, j] *= f
            if metrica in ("tickets", "ambas"):
                K[tt, j] = max(1, round(K[tt, j] * f))
            clave.append({"t": tt, "j": j, "tipo": tipo, "tamano": tamano, "metrica": metrica, "duracion": dur,
                          "impacto_eur": float(V[tt, j] - antes) if metrica != "tickets"
                          else float((K[tt, j] - D.K[tt, j]) * (antes / max(D.K[tt, j], 1)))})
        usado[max(0, t - 7):t + dur + 7, j] = True

    def tabla(filas, extra):
        df = pd.DataFrame(filas, columns=["t", "j"] + extra)
        df["restaurante_id"] = s.restaurante_id.to_numpy()[df.j]
        df["canal"] = s.canal.to_numpy()[df.j]
        df["fecha"] = D.fechas[df.t].strftime("%Y-%m-%d")
        return df

    clave_df = tabla(clave, ["tipo", "tamano", "metrica", "duracion", "impacto_eur"])
    trampas_df = tabla(trampas, ["trampa"])
    return replace(D, V=V, K=K), clave_df, trampas_df


def regla_sencilla(D: reto.Datos, umbral: float = 0.5, semanas: int = 4) -> pd.DataFrame:
    """Comparación: mediana del mismo día de la semana de las semanas anteriores y un umbral fijo (±50 %)."""
    T, S = D.V.shape
    pila = np.full((semanas, T, S), np.nan)
    for k in range(1, semanas + 1):
        pila[k - 1, 7 * k:] = D.V[:T - 7 * k]
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            esp = np.nanmedian(pila, axis=0)
        r = D.V / esp - 1
    cand = ~np.isnan(D.V) & (np.abs(np.nan_to_num(r)) >= umbral) & (np.sum(~np.isnan(pila), axis=0) >= 2)
    cand[D.fechas < INICIO_RETO] = False
    t, j = np.nonzero(cand)
    return pd.DataFrame({"restaurante_id": D.series.restaurante_id.to_numpy()[j], "canal": D.series.canal.to_numpy()[j],
                         "fecha": D.fechas[t].strftime("%Y-%m-%d"), "tipo": np.where(r[t, j] < 0, "caida", "subida"),
                         "score": np.abs(r[t, j])}).sort_values("score", ascending=False, kind="stable")


def detector(D: reto.Datos) -> pd.DataFrame:
    """El detector de la entrega sin modelo: la definición de `reto.py` (lo esperado + reglas + días compartidos)."""
    a = reto.alertas_historicas(reto.referencia_historica(D))
    return a[pd.to_datetime(a.fecha) >= INICIO_RETO]


def _por_grupo(alertas: pd.DataFrame, clave: pd.DataFrame) -> pd.DataFrame:
    """Recall (con tipo) de las anomalías inyectadas por canal, tamaño, tipo, métrica y duración."""
    hechas = {tuple(x) for x in alertas[CLAVE + ["tipo"]].astype(str).values}
    c = clave.assign(acierta=[tuple(x) in hechas for x in clave[CLAVE + ["tipo"]].astype(str).values])
    filas = []
    for col in ("canal", "tamano", "tipo", "metrica", "duracion"):
        for v, g in c.groupby(col):
            filas.append({"grupo": col, "valor": v, "anomalias": len(g), "recall": round(float(g.acierta.mean()), 3)})
    return pd.DataFrame(filas)


def _trampas(alertas: pd.DataFrame, trampas: pd.DataFrame) -> dict:
    hechas = {tuple(x) for x in alertas[CLAVE].astype(str).values}
    t = trampas.assign(alerta=[tuple(x) in hechas for x in trampas[CLAVE].astype(str).values])
    return {k: {"dias": int(len(g)), "alertas": int(g.alerta.sum())} for k, g in t.groupby("trampa")}


def medir(D: reto.Datos, semilla: int = 7, n: int = 600) -> dict:
    """Ejecuta el banco completo y devuelve las métricas de los dos detectores."""
    base = reto.referencia_historica(D)
    a_base = reto.alertas_historicas(base)
    D2, clave, trampas = inyectar(D, base, semilla=semilla, n=n)
    claves_base = {tuple(x) for x in a_base[CLAVE].astype(str).values}
    out = {"semilla": semilla, "anomalias_inyectadas": len(clave),
           "trampas": {k: int(v) for k, v in trampas.trampa.value_counts().sort_index().items()}, "detectores": {}}
    grupos = []
    for nombre, f in (("vigia", detector), ("regla_sencilla", regla_sencilla)):
        a = f(D2)
        m = metricas_reto(a, clave[CLAVE + ["tipo", "impacto_eur"]])
        nuevas = a[[tuple(x) not in claves_base for x in a[CLAVE].astype(str).values]]
        m_n = metricas_reto(nuevas, clave)
        m["precision_sin_base"] = m_n["precision"]
        m["precision_100_sin_base"] = m_n["precision_100"]
        m["trampas_con_alerta"] = _trampas(a, trampas)
        out["detectores"][nombre] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}
        grupos.append(_por_grupo(a, clave).assign(detector=nombre))
    out["por_grupo"] = pd.concat(grupos, ignore_index=True)
    return out


def resumen(r: dict) -> str:
    lin = [f"Banco de pruebas · semilla {r['semilla']} · {r['anomalias_inyectadas']} días con anomalía inyectada · "
           f"trampas: " + ", ".join(f"{k} {v}" for k, v in r["trampas"].items()), ""]
    lin.append(f"{'detector':16s} {'F1':>6s} {'P':>6s} {'R':>6s} {'F1 det':>7s} {'P@100':>6s} {'R €':>6s} "
               f"{'P sin base':>10s} {'P@100 s.b.':>10s}  alertas en trampas")
    for nombre, m in r["detectores"].items():
        tr = ", ".join(f"{k} {v['alertas']}/{v['dias']}" for k, v in m["trampas_con_alerta"].items())
        lin.append(f"{nombre:16s} {m['f1']:6.3f} {m['precision']:6.3f} {m['recall']:6.3f} {m['f1_deteccion']:7.3f} "
                   f"{m['precision_100']:6.3f} {m['recall_impacto']:6.3f} {m['precision_sin_base']:10.3f} "
                   f"{m['precision_100_sin_base']:10.3f}  {tr}")
    lin += ["", "Recall por grupo (Vigía):"]
    g = r["por_grupo"]
    for col, sub in g[g.detector == "vigia"].groupby("grupo", sort=False):
        lin.append(f"  {col:9s} " + " · ".join(f"{v} {x:.2f} ({n})" for v, x, n in
                                                 zip(sub.valor, sub.recall, sub.anomalias)))
    lin += ["", "Ojo: los datos ya traen anomalías reales sin etiquetar; el banco las cuenta como fallos, así que la "
                "precisión real es mayor. «P sin base» no cuenta las alertas que ya salían en los datos sin tocar."]
    return "\n".join(lin)


def argumentos(p: argparse.ArgumentParser) -> None:
    p.add_argument("--datos", default="data/rbe", help="carpeta con los datos del reto")
    p.add_argument("--anomalias", type=int, default=600, help="anomalías a inyectar")
    p.add_argument("--salida", default="outputs/rbe", help="carpeta de resultados (fuera de git)")


def comando(cfg, a) -> int:
    datos = Path(getattr(a, "datos", "data/rbe"))
    datos = datos if datos.is_absolute() else RAIZ / datos
    salida = Path(getattr(a, "salida", "outputs/rbe"))
    salida = salida if salida.is_absolute() else RAIZ / salida
    r = medir(reto.cargar(datos, cfg), semilla=a.semilla, n=getattr(a, "anomalias", 600))
    salida.mkdir(parents=True, exist_ok=True)
    r["por_grupo"].to_csv(salida / "banco_por_grupo.csv", index=False)
    (salida / "banco.json").write_text(json.dumps({k: v for k, v in r.items() if k != "por_grupo"}, ensure_ascii=False,
                                                  indent=2), encoding="utf-8")
    print(resumen(r))
    return 0
