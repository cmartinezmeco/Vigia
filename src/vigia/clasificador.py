"""XGBoost que aprende nuestra definición de anomalía.

1. Definición (regla, `reto.alertas_historicas`): un día es anomalía si el cambio frente a lo esperado es material,
   es extremo para la variabilidad habitual de ese local y canal, no tiene explicación de calendario o de
   ciclo de vida del local y no es un evento general (no se mueve a la vez buena parte de su comunidad o de España).
   Con ella se etiquetan los datos reales: es la "verdad" que queremos que el modelo aprenda.
2. Modelo: un clasificador XGBoost recibe, para cada restaurante · canal · día candidato, variables de contexto
   (desviación frente al último mes y a los dos últimos meses, variabilidad propia, evolución de la cadena, cuántos
   locales de su comunidad y de España se desvían ese día, otros canales del local, día anterior, calendario) y
   estima la probabilidad de que sea anomalía según la definición.
3. Validación: temporal (`vigia evaluar`: entrena hasta 09/2025 y mide en el último año) y, para puntuar todo el
   histórico, cruzada por bloques de 4 semanas (cada día lo puntúa un modelo que no ha visto su bloque).

La probabilidad del modelo ordena las alertas (columna score): qué revisar primero.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import reto
from .reto import Datos

VENTANAS = (4, 8)
MIN_POSITIVOS = 25         # anomalías mínimas para entrenar un bloque
Z_CONTEXTO = 3.0            # desviación a partir de la cual un local cuenta como "desviado" en el contexto


def _referencias(D: Datos) -> dict:
    return {w: reto.referencia_historica(D, semanas=w, min_semanas=max(2, w // 2)) for w in VENTANAS}


def _cumple(r: reto.Resultado) -> np.ndarray:
    """+1 / -1 si el día cumple la parte local de la definición (material y extremo) subiendo / bajando, si no 0."""
    with np.errstate(all="ignore"):
        lv, lk = np.log(r.D.V / r.esperado_v), np.log(r.D.K / r.esperado_k)
        cv = (np.abs(np.expm1(lv)) > reto.BANDA_PCT) & (np.abs(r.zv) > reto.UMBRAL_Z)
        ck = (np.abs(np.expm1(lk)) > reto.BANDA_PCT) & (np.abs(r.zk) > reto.UMBRAL_Z)
    usa_k = ck & (~cv | (np.abs(np.nan_to_num(r.zk)) > np.abs(np.nan_to_num(r.zv))))
    z = np.where(usa_k, r.zk, r.zv)
    return np.where(cv | ck, np.sign(np.nan_to_num(z)), 0.0)


def _contexto(D: Datos, z: np.ndarray, valido: np.ndarray, umbral: float = None, prefijo: str = "") -> dict:
    """Cuántos restaurantes se desvían a la vez (mismo sentido) en su comunidad y en España."""
    rest = D.series.restaurante_id.values
    com = D.restaurantes.set_index("restaurante_id").comunidad_autonoma.reindex(rest).fillna("?").values
    zz = np.where(valido, np.nan_to_num(z), 0.0)
    u = Z_CONTEXTO if umbral is None else umbral
    out = {}
    for signo, nombre in ((1, "sube"), (-1, "baja")):
        dev = (signo * zz) > u
        # un restaurante cuenta una vez aunque se desvíen varios canales
        df = pd.DataFrame(dev)
        df.columns = pd.MultiIndex.from_arrays([com, rest])
        por_rest = df.T.groupby(level=[0, 1]).max().T                        # (T, restaurantes)
        n_com = por_rest.T.groupby(level=0).sum().T                         # (T, comunidades)
        n_esp = por_rest.sum(axis=1).values                                  # (T,)
        activos = pd.DataFrame(valido).T.groupby([com, rest]).max().T.T.groupby(level=0).sum().T
        out[f"{prefijo}com_{nombre}"] = n_com.reindex(columns=com).values
        out[f"{prefijo}com_{nombre}_frac"] = (n_com / activos.clip(lower=1)).reindex(columns=com).values
        out[f"{prefijo}esp_{nombre}"] = np.repeat(n_esp[:, None], D.S, axis=1)
    return out


def variables(D: Datos) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, reto.Resultado]:
    """Tabla de variables de los días candidatos (con ventas y sin explicación)."""
    refs = _referencias(D)
    principal = reto.referencia_historica(D)       # la de la definición (config/rbe.yaml), con la que se etiqueta
    cand = ~np.isnan(D.V) & ~principal.explicado
    t, j = np.nonzero(cand)
    f = D.fechas[t]
    X = pd.DataFrame({"canal": pd.Categorical(D.series.canal.values[j]),
                      "dia_semana": f.dayofweek.values, "mes": f.month.values})
    with np.errstate(all="ignore"):
        for w, r in refs.items():
            X[f"desv_ventas_{w}s"] = np.log(D.V / r.esperado_v)[t, j]
            X[f"desv_tickets_{w}s"] = np.log(D.K / r.esperado_k)[t, j]
            X[f"z_ventas_{w}s"] = r.zv[t, j]
            X[f"z_tickets_{w}s"] = r.zk[t, j]
        p = principal
        X["variab_ventas"] = (np.log(D.V / p.esperado_v) / p.zv)[t, j]
        X["variab_tickets"] = (np.log(D.K / p.esperado_k) / p.zk)[t, j]
        X["cadena_ventas"] = p.mercado_v[t, j]
        X["cadena_tickets"] = p.mercado_k[t, j]
        X["nivel_ventas"] = np.log(p.esperado_v)[t, j]
        X["nivel_tickets"] = np.log(p.esperado_k)[t, j]
        zmax = np.where(np.abs(np.nan_to_num(p.zk)) > np.abs(np.nan_to_num(p.zv)), p.zk, p.zv)
    zmax = np.where(np.isfinite(zmax), zmax, np.nan)        # series sin variabilidad: sin dato, no infinito
    X["z_dia_anterior"] = np.vstack([np.full((1, D.S), np.nan), zmax[:-1]])[t, j]
    # otros canales del mismo restaurante ese día
    rest = D.series.restaurante_id.values
    za = pd.DataFrame(np.nan_to_num(zmax))
    za.columns = rest
    suma = za.T.groupby(level=0).sum().T.reindex(columns=rest).values
    n = pd.DataFrame(~np.isnan(zmax)).set_axis(rest, axis=1).T.groupby(level=0).sum().T.reindex(columns=rest).values
    X["z_otros_canales"] = ((suma - np.nan_to_num(zmax)) / np.clip(n - 1, 1, None))[t, j]
    ctx = _contexto(D, zmax, cand)
    cumple = _cumple(principal)
    X["cumple_local"] = cumple[t, j]
    ctx.update(_contexto(D, cumple, cand, umbral=0.5, prefijo="def_"))
    for k, M in ctx.items():
        X[k] = M[t, j]
    num = X.select_dtypes(include=[np.number]).columns
    X[num] = X[num].replace([np.inf, -np.inf], np.nan)
    signo = np.sign(np.nan_to_num(zmax[t, j]))
    return X, t, j, signo, principal


def _modelo(semilla: int = 0, arboles: int = 300):
    from xgboost import XGBClassifier
    return XGBClassifier(n_estimators=arboles, max_depth=6, learning_rate=0.08, subsample=0.8,
                         colsample_bytree=0.8, min_child_weight=10, tree_method="hist",
                         enable_categorical=True, max_cat_to_onehot=1, n_jobs=-1, random_state=semilla,
                         eval_metric="logloss")


def _f1_no_usado(prob, etiqueta, signo_pred, signo_real, umbral):
    a = prob >= umbral
    ok = a & etiqueta & (signo_pred == signo_real)
    p = ok.sum() / max(a.sum(), 1)
    r = ok.sum() / max(etiqueta.sum(), 1)
    return 2 * p * r / max(p + r, 1e-9)


def etiquetas(D: Datos, principal: reto.Resultado, t: np.ndarray, j: np.ndarray) -> np.ndarray:
    """1 si el día es anomalía según la definición (regla), 0 si no."""
    a = reto.alertas_historicas(principal)
    sid = {s_: k for k, s_ in enumerate(D.series.serie_id)}
    fid = {f.strftime("%Y-%m-%d"): k for k, f in enumerate(D.fechas)}
    L = np.zeros((D.T, D.S), np.int8)
    if len(a):
        L[[fid[f] for f in a.fecha], [sid[f"{r}|{c}"] for r, c in zip(a.restaurante_id, a.canal)]] = 1
    return L[t, j]


def detectar(D: Datos, grupos: int = 4, bloque_dias: int = 28, arboles: int = 300, semilla: int = 0,
             umbral: float = 0.5, verbose: bool = True) -> dict:
    """Entrena con las etiquetas de la definición, por bloques, y puntúa todos los días candidatos."""
    log = print if verbose else (lambda *a, **k: None)
    X, t, j, signo, principal = variables(D)
    y = etiquetas(D, principal, t, j)
    log(f"Clasificador: {len(X):,} días candidatos · {int(y.sum()):,} anomalías según la definición")
    g = (t // bloque_dias) % grupos
    prob = np.zeros(len(X))
    modelos = []
    for k in range(grupos):
        if y[g != k].sum() < MIN_POSITIVOS:            # muy pocos ejemplos: ese bloque se decide con la definición
            prob[g == k] = y[g == k]
            log(f"  bloque {k + 1}/{grupos}: pocas anomalías para entrenar, se usa la definición")
            continue
        m = _modelo(semilla + k, arboles)
        m.fit(X[g != k], y[g != k])
        prob[g == k] = m.predict_proba(X[g == k])[:, 1]
        modelos.append(m)
        log(f"  bloque {k + 1}/{grupos} listo")
    pred = prob >= umbral
    tp = int((pred & (y == 1)).sum())
    p_, r_ = tp / max(pred.sum(), 1), tp / max(y.sum(), 1)
    f1 = 2 * p_ * r_ / max(p_ + r_, 1e-9)
    log(f"  el modelo reproduce la definición fuera de muestra: precisión {p_:.3f} · recall {r_:.3f} · F1 {f1:.3f}")
    return {"X": X, "t": t, "j": j, "signo": signo, "prob": prob, "y": y, "umbral": umbral, "f1_definicion": f1,
            "modelos": modelos, "referencia": principal}


def alertas(D: Datos, det: dict, umbral: float | None = None) -> pd.DataFrame:
    """Tabla de alertas en el formato de la entrega (score = probabilidad × 100)."""
    u = det["umbral"] if umbral is None else umbral
    sel = det["prob"] >= u
    t, j, r = det["t"][sel], det["j"][sel], det["referencia"]
    V, K = D.V, D.K
    with np.errstate(all="ignore"):
        rv, rk = V[t, j] / r.esperado_v[t, j], K[t, j] / r.esperado_k[t, j]
    usa_k = np.abs(np.nan_to_num(r.zk[t, j])) > np.abs(np.nan_to_num(r.zv[t, j]))
    s = D.series.iloc[j]
    df = pd.DataFrame({
        "restaurante_id": s.restaurante_id.values, "canal": s.canal.values,
        "fecha": D.fechas[t].strftime("%Y-%m-%d"),
        "tipo": np.where(det["signo"][sel] < 0, "caida", "subida"),
        "score": np.round(det["prob"][sel] * 100, 2),
        "metrica": np.where(usa_k, "tickets", "ventas"),
        "desviacion_pct": np.round((np.where(usa_k, rk, rv) - 1) * 100, 1),
        "ventas": np.round(V[t, j], 2), "ventas_esperadas": np.round(r.esperado_v[t, j], 2),
        "tickets": K[t, j], "tickets_esperados": np.round(r.esperado_k[t, j], 1),
        "impacto_estimado_eur": np.round(V[t, j] - r.esperado_v[t, j], 2),
        "z_ventas": np.round(r.zv[t, j], 2), "z_tickets": np.round(r.zk[t, j], 2),
        "probabilidad": np.round(det["prob"][sel], 4),
    })
    df = df.assign(_z=np.maximum(np.abs(df.z_ventas.fillna(0)), np.abs(df.z_tickets.fillna(0))))
    return df.sort_values(["score", "_z"], ascending=False).drop(columns="_z").reset_index(drop=True)


def importancia(det: dict) -> pd.DataFrame:
    filas = []
    for m in det["modelos"]:
        g = m.get_booster().get_score(importance_type="total_gain")
        tot = sum(g.values()) or 1
        filas.append({k: v / tot for k, v in g.items()})
    imp = pd.DataFrame(filas).fillna(0).mean().sort_values(ascending=False)
    nombre = [NOMBRES.get(v, v) for v in imp.index]
    return pd.DataFrame({"modelo": "clasificador", "variable": imp.index, "nombre": nombre,
                         "importancia": np.round(imp.values, 4)})


NOMBRES = {
    "z_tickets_8s": "Desviación de tickets frente a los dos últimos meses (en variabilidad propia)",
    "z_ventas_8s": "Desviación de ventas frente a los dos últimos meses (en variabilidad propia)",
    "z_tickets_4s": "Desviación de tickets frente al último mes (en variabilidad propia)",
    "z_ventas_4s": "Desviación de ventas frente al último mes (en variabilidad propia)",
    "desv_tickets_8s": "Cambio de tickets frente a los dos últimos meses", "desv_ventas_8s": "Cambio de ventas frente a los dos últimos meses",
    "desv_tickets_4s": "Cambio de tickets frente al último mes", "desv_ventas_4s": "Cambio de ventas frente al último mes",
    "com_sube_frac": "Locales de la comunidad que suben ese día", "com_baja_frac": "Locales de la comunidad que bajan ese día",
    "com_sube": "Nº de locales de la comunidad que suben", "com_baja": "Nº de locales de la comunidad que bajan",
    "esp_sube": "Nº de locales de España que suben", "esp_baja": "Nº de locales de España que bajan",
    "z_dia_anterior": "Desviación del día anterior", "z_otros_canales": "Desviación de los otros canales del local",
    "variab_ventas": "Variabilidad habitual (ventas)", "variab_tickets": "Variabilidad habitual (tickets)",
    "cadena_ventas": "Evolución de la cadena ese día (ventas)", "cadena_tickets": "Evolución de la cadena ese día (tickets)",
    "nivel_ventas": "Nivel de venta esperado", "nivel_tickets": "Nivel de tickets esperado",
    "canal": "Canal", "dia_semana": "Día de la semana", "mes": "Mes",
    "cumple_local": "Cambio material y extremo para el local",
    "def_com_sube_frac": "Parte de la comunidad con subida material ese día", "def_com_baja_frac": "Parte de la comunidad con caída material ese día",
    "def_com_sube": "Locales de la comunidad con subida material", "def_com_baja": "Locales de la comunidad con caída material",
    "def_esp_sube": "Locales de España con subida material", "def_esp_baja": "Locales de España con caída material",
}
