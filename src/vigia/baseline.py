"""Patrón esperado ("lo habitual") y desviaciones estandarizadas.

Idea central, en tres capas que se restan una a una del logaritmo de la métrica:

  1. Lo habitual del propio local  -> mediana de los mismos días de la semana anteriores.
       · referencia RÁPIDA (6 semanas previas): sigue de cerca al local; sirve para días raros.
       · referencia LENTA  (semanas 5 a 12 hacia atrás): "cómo estaba antes"; sirve para
         ver cambios sostenidos, porque no se contamina con las últimas semanas.
  2. Calendario -> efecto de festivo / no lectivo / evento / campaña, estimado con regresión
       robusta (Huber) por canal sobre toda la red.
  3. Comparables -> mediana de la desviación de los restaurantes del mismo grupo
       (país · canal), solo cuando el movimiento común es claro (umbral suave). Si todos caen a la vez (lluvia, huelga, partido) no es un
       problema del local: es una alerta de MERCADO, no 190 alertas.

Lo que queda es la desviación propia del local. Se divide por su variabilidad normal
(MAD móvil) y eso es la "rareza" (z robusto) que usa el detector.

Todo es causal: para el día t solo se usa información anterior a t, salvo los efectos de
calendario (se pueden congelar con `fecha_corte_ajuste`).
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor

from .config import Cfg
from .io import FLAGS, Panel


def _mediana_lags(L: np.ndarray, lags: list[int], min_obs: int) -> np.ndarray:
    T, S = L.shape
    pila = np.full((len(lags), T, S), np.nan)
    for i, lag in enumerate(lags):
        if lag < T:
            pila[i, lag:] = L[:-lag]
    n = (~np.isnan(pila)).sum(0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        med = np.nanmedian(pila, axis=0)
    med[n < min_obs] = np.nan
    return med


def _grupos_comparables(series: pd.DataFrame, minimo: int) -> np.ndarray:
    """Grupo de comparables de cada serie: país · canal si hay suficientes restaurantes; si no, el canal en toda la red.

    Se agrupa por país (el tiempo, las huelgas o los partidos son comunes al país) y no por marca:
    lo específico de marca (campañas) ya lo recoge el calendario, y grupos pequeños meten más ruido del que quitan.
    """
    niveles = [["pais", "canal"], ["canal"]]
    grupo = np.array([""] * len(series), dtype=object)
    for cols in niveles:
        clave = series[cols].astype(str).agg(" · ".join, axis=1)
        tam = clave.map(clave.value_counts())
        usar = (grupo == "") & (tam.values >= minimo)
        grupo[usar] = clave.values[usar]
    grupo[grupo == ""] = "sin grupo"
    return grupo


def _mediana_grupo(R: np.ndarray, grupo: np.ndarray, umbral_se: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Movimiento común del grupo, con umbral suave.

    La mediana de un grupo tiene su propio error (se). Si el movimiento común no supera `umbral_se` veces ese
    error, se considera que no hay movimiento común y no se resta nada: así no se inyecta ruido en cada serie.
    """
    M, B, Z = np.zeros_like(R), np.zeros_like(R), np.zeros_like(R)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        for g in np.unique(grupo):
            if g == "sin grupo":
                continue
            cols = np.where(grupo == g)[0]
            sub = R[:, cols]
            med = np.nanmedian(sub, axis=1)
            n = np.maximum((~np.isnan(sub)).sum(1), 1)
            disp = 1.4826 * np.nanmedian(np.abs(sub - med[:, None]), axis=1)
            # La dispersión de un solo día es inestable en grupos pequeños: suelo = su mediana histórica (solo pasado)
            disp = np.maximum(disp, pd.Series(disp).expanding(min_periods=1).median().shift(1).bfill().values)
            se = 1.2533 * disp / np.sqrt(n)
            # Parte lenta del movimiento común (deriva estacional de la zona): mediana móvil de 7 días, siempre se resta.
            # Parte diaria (lluvia, huelga, partido): solo si supera el umbral de error.
            lenta = pd.Series(med).rolling(7, min_periods=3).median().fillna(0.0).values
            dia = np.nan_to_num(med) - lenta
            suave = lenta + np.sign(dia) * np.maximum(np.abs(dia) - umbral_se * se, 0.0)
            M[:, cols] = suave[:, None]
            B[:, cols] = med[:, None]
            Z[:, cols] = (med / np.maximum(se, 0.005))[:, None]
    return np.nan_to_num(M), np.nan_to_num(B), np.nan_to_num(Z)


def _escala(E: np.ndarray, ventana: int, minimo: float) -> np.ndarray:
    """Variabilidad normal de cada serie: 1,4826 × mediana móvil de |desviación|, solo con el pasado."""
    df = pd.DataFrame(np.abs(E))
    movil = df.rolling(ventana, min_periods=28).median().shift(1)
    expansiva = df.expanding(min_periods=14).median().shift(1)
    s = (1.4826 * movil.fillna(expansiva)).values
    return np.maximum(s, minimo)


@dataclass
class Ajuste:
    """Resultado del patrón esperado para una métrica (matrices fechas × series)."""
    y: np.ndarray            # valor real
    esp_rapido: np.ndarray   # esperado (referencia rápida + calendario + mercado)
    esp_lento: np.ndarray    # esperado (referencia lenta + calendario + mercado)
    e_rapido: np.ndarray     # desviación propia (log) frente a referencia rápida
    e_lento: np.ndarray
    z_rapido: np.ndarray     # rareza
    z_lento: np.ndarray
    s_rapido: np.ndarray     # variabilidad normal
    s_lento: np.ndarray
    m_rapido: np.ndarray     # movimiento de los comparables (log)
    m_lento: np.ndarray
    m_bruto: np.ndarray      # movimiento de los comparables sin umbral suave
    z_mercado: np.ndarray    # movimiento de comparables dividido por su error (significación)
    efecto_cal: np.ndarray   # efecto de calendario aplicado (log)
    betas: dict              # canal -> {indicador: efecto}
    grupo: np.ndarray        # grupo de comparables de cada serie


def ajustar_metrica(Y: np.ndarray, panel: Panel, cfg: Cfg, fecha_corte_ajuste: str | None = None) -> Ajuste:
    b = cfg.baseline
    T, S = Y.shape
    # Suelo para ceros (cierres): 5 % del nivel típico de la serie visto HASTA ese día (sin mirar al futuro)
    nivel = pd.DataFrame(np.where(Y > 0, Y, np.nan)).expanding(min_periods=1).median().bfill().values
    suelo = np.maximum(0.05 * np.nan_to_num(nivel, nan=1.0), 1e-6)
    L = np.log(np.maximum(Y, suelo))                     # NaN se conserva

    # Días con festivo o evento no alimentan la referencia (son atípicos por definición)
    atipico = (panel.flags["festivo"] + panel.flags["evento"]) > 0
    canales = panel.series.canal.values
    entrenamiento = np.ones(T, dtype=bool)
    if fecha_corte_ajuste:
        entrenamiento = panel.fechas < pd.Timestamp(fecha_corte_ajuste)

    # --- Efectos de calendario (iterativo: estimar, descontar, volver a estimar) ---
    X = np.stack([panel.flags[f] for f in FLAGS], axis=-1)        # (T, S, F)
    betas = {c: np.zeros(len(FLAGS)) for c in np.unique(canales)}
    efecto = np.zeros((T, S))
    for _ in range(int(b.iteraciones_calendario)):
        Ladj = L - efecto
        ref = _mediana_lags(np.where(atipico, np.nan, Ladj), list(b.lags_lento), int(b.min_obs_lento))
        R = Ladj - ref
        for c in betas:
            cols = np.where(canales == c)[0]
            r = R[entrenamiento][:, cols].ravel()
            x = X[entrenamiento][:, cols, :].reshape(-1, len(FLAGS))
            ok = ~np.isnan(r) & (np.abs(r) < 1.0)
            activos = [j for j in range(len(FLAGS)) if x[ok, j].sum() >= 20]
            if not activos or ok.sum() < 200:
                continue
            xr, rr = x[ok][:, activos], r[ok]
            if len(rr) > 150_000:
                sel = np.random.default_rng(0).choice(len(rr), 150_000, replace=False)
                xr, rr = xr[sel], rr[sel]
            try:
                hub = HuberRegressor(alpha=0.0, epsilon=1.5, max_iter=300).fit(xr, rr)
                for j, a in zip(activos, hub.coef_):
                    betas[c][j] += a
            except Exception:  # pragma: no cover - datos degenerados
                pass
        for c in betas:
            cols = np.where(canales == c)[0]
            efecto[:, cols] = X[:, cols, :] @ betas[c]

    # --- Referencias y desviaciones ---
    Ladj = np.where(atipico, np.nan, L - efecto)
    ref_r = _mediana_lags(Ladj, list(b.lags_rapido), int(b.min_obs_rapido))
    ref_l = _mediana_lags(Ladj, list(b.lags_lento), int(b.min_obs_lento))
    r_r = (L - efecto) - ref_r
    r_l = (L - efecto) - ref_l

    grupo = _grupos_comparables(panel.series, int(b.grupo_comparables_min))
    u = float(b.get("umbral_comparables_se", 2.0))
    (m_r, m_bruto, z_m), (m_l, _, _) = _mediana_grupo(r_r, grupo, u), _mediana_grupo(r_l, grupo, u)
    if not b.get("ajuste_comparables", True):
        # Sin ajuste: un movimiento de todo el país aparece como anomalía de cada restaurante (además de la de mercado)
        m_r, m_l = np.zeros_like(m_r), np.zeros_like(m_l)
    e_r, e_l = r_r - m_r, r_l - m_l

    # Arranque en frío: sin histórico suficiente no se puntúa
    dias_previos = np.cumsum(~np.isnan(Y), axis=0)
    frio = dias_previos < int(b.historia_minima_dias)
    e_r[frio], e_l[frio] = np.nan, np.nan

    s_r = _escala(e_r, int(b.ventana_escala), float(b.escala_minima))
    s_l = _escala(e_l, int(b.ventana_escala), float(b.escala_minima))
    z_r, z_l = e_r / s_r, e_l / s_l

    return Ajuste(
        y=Y, esp_rapido=np.exp(ref_r + efecto + m_r), esp_lento=np.exp(ref_l + efecto + m_l),
        e_rapido=e_r, e_lento=e_l, z_rapido=z_r, z_lento=z_l, s_rapido=s_r, s_lento=s_l,
        m_rapido=m_r, m_lento=m_l, m_bruto=m_bruto, z_mercado=z_m, efecto_cal=efecto,
        betas={c: dict(zip(FLAGS, np.round(v, 4))) for c, v in betas.items()}, grupo=grupo,
    )
