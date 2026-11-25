"""Venta esperada con XGBoost (aprendizaje automático sobre datos tabulares).

Cada fila es un restaurante · canal · día. El modelo aprende la venta (y los tickets) a partir del calendario de la
provincia, las características del local, la temporada y el nivel de la propia serie en las semanas de alrededor.

Validación cruzada por bloques: el periodo se parte en bloques de 4 semanas repartidos en K grupos; cada grupo se
predice con un modelo entrenado con los demás. Así todos los días tienen una predicción hecha sin ver ese día ni su
bloque. Para no aprender de los días raros, el entrenamiento descarta los días explicados (festivos…) y los que la
línea base ya ve muy desviados.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .reto import Datos, Resultado

CAT_REST = ["comunidad_autonoma", "provincia", "tipologia", "tamano", "ubicacion", "imagen", "terraza",
            "distancia_reparto", "estado"]
CAL = ["festivo", "festivo_nacional", "festivo_regional", "festivo_local", "vispera_festivo", "post_festivo",
       "puente", "fecha_especial", "navidad", "semana_santa", "laborable", "finde_largo", "periodo_especial"]


def tabla(D: Datos, base: Resultado) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Tabla de variables (una fila por día con ventas) y sus índices (t, j) en las matrices."""
    hay = ~np.isnan(D.V)
    t, j = np.nonzero(hay)
    f = D.fechas[t]
    s = D.series.iloc[j]
    X = pd.DataFrame({
        "serie": pd.Categorical(s.serie_id.values),
        "restaurante": pd.Categorical(s.restaurante_id.values),
        "canal": pd.Categorical(s.canal.values),
        "dia_semana": f.dayofweek.values,
        "dia_anio": f.dayofyear.values,
        "dia_mes": f.day.values,
        "mes": f.month.values,
        "dias_desde_inicio": (f - D.fechas[0]).days.values,
    })
    for c in CAT_REST:
        X[c] = pd.Categorical(s[c].astype(str).values) if c in s else pd.Categorical(["nan"] * len(s))
    for c in CAL:
        X[c] = D.cal[c][t, j]
    # Nivel de la serie alrededor del día (sin el propio día) y efecto común del día en el canal
    X["ref_ventas"] = np.log1p(base.esperado_v[t, j]) - base.mercado_v[t, j]
    X["ref_tickets"] = np.log1p(base.esperado_k[t, j]) - base.mercado_k[t, j]
    X["mercado_ventas"] = base.mercado_v[t, j]
    X["mercado_tickets"] = base.mercado_k[t, j]
    return X, t, j


def esperado_xgb(D: Datos, base: Resultado, grupos: int = 4, bloque_dias: int = 28, z_entreno: float = 3.5,
                 arboles: int = 400, semilla: int = 0, devolver_modelos: bool = False) -> dict:
    """Log de ventas y tickets esperados por validación cruzada por bloques (dict con matrices (T, S))."""
    from xgboost import XGBRegressor

    X, t, j = tabla(D, base)
    bloque = (t // bloque_dias) % grupos
    limpio = (~base.explicado[t, j]
              & (np.abs(np.nan_to_num(base.zv[t, j], nan=99)) < z_entreno)
              & (np.abs(np.nan_to_num(base.zk[t, j], nan=99)) < z_entreno))
    out, modelos = {}, {}
    for clave, Y in (("ventas", D.V), ("tickets", D.K)):
        y = np.log1p(Y[t, j])
        pred = np.full(len(y), np.nan)
        modelos[clave] = []
        for g in range(grupos):
            tr = (bloque != g) & limpio
            m = XGBRegressor(n_estimators=arboles, max_depth=8, learning_rate=0.08, subsample=0.8,
                             colsample_bytree=0.8, min_child_weight=20, tree_method="hist",
                             enable_categorical=True, max_cat_to_onehot=1, n_jobs=-1, random_state=semilla)
            m.fit(X[tr], y[tr])
            te = bloque == g
            pred[te] = m.predict(X[te])
            modelos[clave].append(m)
        M = np.full((D.T, D.S), np.nan)
        M[t, j] = pred
        out[clave] = M
    if devolver_modelos:
        out["_modelos"] = modelos
        out["_X"] = X
    return out


NOMBRES = {"ref_ventas": "Nivel habitual de la serie (ventas)", "ref_tickets": "Nivel habitual de la serie (tickets)",
           "mercado_ventas": "Movimiento común del canal ese día (ventas)",
           "mercado_tickets": "Movimiento común del canal ese día (tickets)",
           "serie": "Restaurante y canal", "restaurante": "Restaurante", "canal": "Canal",
           "dia_semana": "Día de la semana", "dia_anio": "Época del año", "dia_mes": "Día del mes", "mes": "Mes",
           "dias_desde_inicio": "Tendencia en el tiempo", "comunidad_autonoma": "Comunidad autónoma",
           "provincia": "Provincia", "tipologia": "Tipología del local", "tamano": "Tamaño del local",
           "ubicacion": "Ubicación", "imagen": "Imagen del local", "terraza": "Terraza",
           "distancia_reparto": "Radio de reparto", "estado": "Estado operativo",
           "festivo": "Festivo", "festivo_nacional": "Festivo nacional", "festivo_regional": "Festivo autonómico",
           "festivo_local": "Festivo local", "vispera_festivo": "Víspera de festivo", "post_festivo": "Día después de festivo",
           "puente": "Puente", "fecha_especial": "Fecha especial", "navidad": "Navidad", "semana_santa": "Semana Santa",
           "laborable": "Laborable", "finde_largo": "Fin de semana largo", "periodo_especial": "Periodo especial"}


def importancia(modelos: dict) -> pd.DataFrame:
    """Importancia media (ganancia normalizada) de cada variable en los modelos de ventas y tickets."""
    filas = []
    for clave, ms in modelos.items():
        tot = {}
        for m in ms:
            g = m.get_booster().get_score(importance_type="total_gain")
            s = sum(g.values()) or 1
            for k, v in g.items():
                tot[k] = tot.get(k, 0) + v / s / len(ms)
        for k, v in tot.items():
            filas.append({"modelo": clave, "variable": k, "nombre": NOMBRES.get(k, k), "importancia": round(v, 4)})
    return pd.DataFrame(filas).sort_values(["modelo", "importancia"], ascending=[True, False]).reset_index(drop=True)
