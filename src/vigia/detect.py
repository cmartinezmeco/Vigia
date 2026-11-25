"""Detección de episodios: días raros, cambios sostenidos (nivel / tendencia), recuperaciones y mercado.

Un "episodio" es la unidad de alerta: un restaurante·canal, un tipo y un rango de fechas.
Negocio no quiere 20 filas por la misma caída: quiere una alerta que diga desde cuándo.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .baseline import Ajuste
from .config import Cfg
from .io import TOTAL, Panel


def _mediana_centrada(x: np.ndarray, semiventana: int = 7) -> np.ndarray:
    return pd.Series(x).rolling(2 * semiventana + 1, center=True, min_periods=4).median().values


def _cambios_serie(aj: Ajuste, j: int, d: Cfg) -> list[dict]:
    """Cambios sostenidos con dos acumuladores CUSUM bilaterales y cierre del episodio.

    · vía RÁPIDA: acumula la rareza frente a las 6 semanas previas -> escalones bruscos, en pocos días.
    · vía LENTA: acumula la rareza frente a "cómo estaba antes" (semanas 5-12) -> derivas graduales.
    Cada vía tiene una holgura mínima absoluta: lo que la estacionalidad propia del local puede mover la
    serie en ese horizonte no se acumula. La alarma exige además persistencia y tamaño mínimo del cambio.
    Una vez abierto, el episodio se sigue con la referencia lenta hasta que vuelve o pasa a ser lo normal.
    """
    z_l, e_l, s_l = aj.z_lento[:, j], aj.e_lento[:, j], aj.s_lento[:, j]
    z_r, e_r, s_r = aj.z_rapido[:, j], aj.e_rapido[:, j], aj.s_rapido[:, j]
    T = len(z_l)
    clip = float(d.cusum_clip)
    vias = [  # nombre, z, e, escala, holgura relativa, holgura absoluta, umbral, cambio mínimo
        ("rapida", z_r, e_r, s_r, float(d.cusum_k), np.log1p(float(d.holgura_rapida_pct)), float(d.cusum_h_rapido),
         np.log1p(float(d.cambio_min_pct))),
        ("lenta", z_l, e_l, s_l, float(d.cusum_k), np.log1p(float(d.holgura_lenta_pct)), float(d.cusum_h_lento),
         np.log1p(float(d.cambio_min_lento_pct))),
    ]
    acum = {(v[0], sg): 0.0 for v in vias for sg in (1, -1)}
    ini = {k: 0 for k in acum}
    cierre = float(d.cierre_ratio) * np.log1p(float(d.cambio_min_pct))
    episodios: list[dict] = []
    abierto: dict | None = None
    for t in range(T):
        if np.isnan(z_l[t]) or np.isnan(z_r[t]):
            continue
        ult_l = e_l[max(0, t - 6):t + 1]
        ult_l = ult_l[~np.isnan(ult_l)]
        med_l = float(np.median(ult_l)) if len(ult_l) else 0.0
        if abierto is not None:
            sg = abierto["signo"]
            dur = t - abierto["t_ini"]
            fin_max = dur >= int(d.max_dias_cambio)
            if (sg * med_l < cierre and t - abierto["t_det"] >= 3) or fin_max:
                abierto["t_fin"] = max(abierto["t_det"], t - (0 if fin_max else 3))
                abierto["motivo_cierre"] = "nueva_normalidad" if fin_max else "vuelta"
                episodios.append(abierto)
                abierto = None
                for k_ in acum:
                    acum[k_], ini[k_] = 0.0, t + 1
            continue
        for nombre, z, e, s, k_rel, k_abs, h, minimo in vias:
            zc = float(np.clip(z[t], -clip, clip))
            k = max(k_rel, k_abs / s[t]) if s[t] > 0 else k_rel
            for sg in (1, -1):
                clave = (nombre, sg)
                if acum[clave] == 0.0:
                    ini[clave] = t
                acum[clave] = max(0.0, acum[clave] + sg * zc - k)
                if acum[clave] < h or abierto is not None:
                    continue
                ult = e[max(0, t - 6):t + 1]
                ult = ult[~np.isnan(ult)]
                if int((sg * ult > 0).sum()) >= int(d.persistencia_min_dias) and sg * float(np.median(ult)) >= minimo:
                    abierto = {"tipo": "cambio", "signo": sg, "t_ini": ini[clave], "t_det": t, "t_fin": None,
                               "cusum": acum[clave], "via": nombre, "motivo_cierre": "abierta"}
    if abierto is not None:
        abierto["t_fin"] = T - 1
        episodios.append(abierto)
    return episodios


def _fusionar_continuaciones(eps: list[dict], margen: int) -> list[dict]:
    """Un cambio del mismo signo que reaparece poco después de cerrarse el anterior es el MISMO cambio:
    se alarga el episodio en vez de emitir una alerta nueva."""
    out: list[dict] = []
    for ep in eps:
        if out and out[-1]["signo"] == ep["signo"] and ep["t_ini"] - out[-1]["t_fin"] <= margen:
            out[-1]["t_fin"] = ep["t_fin"]
            out[-1]["motivo_cierre"] = ep["motivo_cierre"]
        else:
            out.append(ep)
    return out


def _forma_cambio(t_ini: int, t_fin: int, e: np.ndarray, ventana: int = 49) -> float | None:
    """Cuánto de la desviación final se ha ido ganando DESPUÉS del inicio (0 = escalón, 1 = rampa pura)."""
    seg = e[t_ini:min(t_fin, t_ini + ventana) + 1]
    x = np.arange(len(seg))[~np.isnan(seg)]
    y = seg[~np.isnan(seg)]
    if len(y) < 18:
        return None
    pend, corte = np.polyfit(x, y, 1)
    fin = corte + pend * x.max()
    return float((fin - corte) / fin) if abs(fin) > 1e-6 else 0.0


def _clasificar_cambio(ep: dict, e: np.ndarray, umbral: float) -> str:
    """Nivel (escalón) o tendencia (deriva gradual), según cómo evoluciona la desviación tras el inicio."""
    forma = _forma_cambio(ep["t_ini"], ep["t_fin"], e)
    ep["forma"] = forma
    if forma is None:
        return "cambio_nivel"                      # provisional: aún no hay recorrido para ver la forma
    return "cambio_tendencia" if forma > umbral else "cambio_nivel"


def _rachas(flag: np.ndarray, signo: np.ndarray, hueco: int = 1) -> list[tuple[int, int, int]]:
    """Agrupa días marcados contiguos (mismo signo) en rachas (t_ini, t_fin, signo)."""
    out, idx = [], np.where(flag)[0]
    if len(idx) == 0:
        return out
    ini = ant = idx[0]
    for t in idx[1:]:
        if t - ant > hueco + 0 or signo[t] != signo[ini]:
            out.append((ini, ant, int(signo[ini])))
            ini = t
        ant = t
    out.append((ini, ant, int(signo[ini])))
    return out


def detectar(panel: Panel, aj: Ajuste, cfg: Cfg) -> pd.DataFrame:
    """Devuelve la tabla de episodios (sin medir todavía impacto ni prioridad)."""
    d = cfg.deteccion
    T, S = aj.y.shape
    ratio = aj.y / aj.esp_rapido
    filas: list[dict] = []
    min_dev = float(d.desviacion_min_pct)

    for j in range(S):
        z_l, e_l, z_r = aj.z_lento[:, j], aj.e_lento[:, j], aj.z_rapido[:, j]
        if np.all(np.isnan(z_r)):
            continue
        # 1) Cambios sostenidos
        cambios = _fusionar_continuaciones(_cambios_serie(aj, j, d), int(d.dias_continuacion))
        previos: list[dict] = []
        en_cambio = np.zeros(T, dtype=int)
        for ep in cambios:
            ep["tipo"] = _clasificar_cambio(ep, e_l, float(d.forma_tendencia))
            for p in previos:
                # Tras un cambio temporal, la referencia "de antes" queda contaminada: la vuelta se ve como cambio opuesto
                if p["signo"] == -ep["signo"] and 20 <= ep["t_ini"] - p["t_ini"] <= 130:
                    ep["tipo"] = "recuperacion"
            previos.append(ep)
            en_cambio[ep["t_ini"]:ep["t_fin"] + 1] = ep["signo"]
            seg = np.abs(z_l[ep["t_ini"]:ep["t_fin"] + 1])
            filas.append({"j": j, "tipo": ep["tipo"], "signo": ep["signo"], "t_ini": ep["t_ini"],
                          "t_fin": ep["t_fin"], "t_det": ep["t_det"],
                          "abierta": ep["motivo_cierre"] == "abierta", "motivo_cierre": ep["motivo_cierre"],
                          "rareza": float(np.nanmedian(seg)) if len(seg) else np.nan,
                          "cusum": float(ep["cusum"]), "via": ep["via"], "forma": ep.get("forma")})
        # 2) Días raros. Dentro de un cambio sostenido se mide contra el nuevo nivel local
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            z_local = z_r - np.where(en_cambio != 0, np.nan_to_num(_mediana_centrada(z_r)), 0.0)
        dev = np.abs(ratio[:, j] - 1)
        flag = (np.abs(z_local) >= float(d.z_puntual)) & (dev >= min_dev) & ~np.isnan(z_r)
        # un día del mismo signo que el cambio en curso solo cuenta si destaca sobre el nuevo nivel
        signo = np.sign(np.nan_to_num(z_local)).astype(int)
        for t0, t1, sg in _rachas(flag, signo):
            while t0 <= t1:                                   # trocea rachas largas
                t1b = min(t1, t0 + int(d.max_dias_puntual) - 1)
                filas.append({"j": j, "tipo": "puntual", "signo": sg, "t_ini": t0, "t_fin": t1b, "t_det": t0,
                              "abierta": t1b >= T - 1, "motivo_cierre": "puntual",
                              "rareza": float(np.nanmax(np.abs(z_local[t0:t1b + 1]))), "cusum": np.nan})
                t0 = t1b + 1

    # 3) Mercado: el grupo de comparables entero (país · canal) se mueve a la vez
    for g in np.unique(aj.grupo):
        if g == "sin grupo":
            continue
        j0 = int(np.where(aj.grupo == g)[0][0])
        m, zm = aj.m_bruto[:, j0], aj.z_mercado[:, j0]
        n_g = int((aj.grupo == g).sum())
        flag = (np.abs(zm) >= float(d.z_mercado)) & (np.abs(np.expm1(m)) >= float(d.mercado_min_pct)) & (n_g >= int(d.mercado_min_restaurantes))
        for t0, t1, sg in _rachas(flag, np.sign(m).astype(int)):
            filas.append({"j": j0, "tipo": "mercado", "signo": sg, "t_ini": t0, "t_fin": t1, "t_det": t0,
                          "abierta": t1 >= T - 1, "motivo_cierre": "puntual",
                          "rareza": float(np.max(np.abs(zm[t0:t1 + 1]))), "cusum": np.nan, "grupo": g})

    ep = pd.DataFrame(filas)
    # Tipos activos: con los datos del reto solo cuentan los días raros (puntual). Los cambios de nivel y de
    # tendencia, las recuperaciones y el mercado se apagan en la configuración; el código se conserva.
    activos = d.get("tipos_activos")
    if activos and not ep.empty:
        ep = ep[ep.tipo.isin(list(activos))]
    if ep.empty:
        return ep
    if "grupo" not in ep.columns:
        ep["grupo"] = None
    ep["grupo"] = ep["grupo"].where(ep["grupo"].notna(), pd.Series(aj.grupo[ep.j.values], index=ep.index))
    return ep.sort_values(["t_ini", "j"]).reset_index(drop=True)


def segunda_opinion_if(aj_v: Ajuste, aj_k: Ajuste, cfg: Cfg) -> np.ndarray:
    """Isolation Forest multivariante: percentil de rareza conjunta (ventas, tickets, ticket medio, deriva).

    No decide alertas por sí solo; aporta 'confianza' y es una variable del clasificador supervisado.
    """
    z_tm = (aj_v.e_rapido - aj_k.e_rapido) / np.maximum(aj_v.s_rapido, 1e-6)
    F = np.stack([aj_v.z_rapido, aj_k.z_rapido, z_tm, aj_v.z_lento], axis=-1)
    T, S, _ = F.shape
    plano = F.reshape(-1, F.shape[-1])
    ok = ~np.isnan(plano).any(1)
    out = np.full(T * S, np.nan)
    if ok.sum() < 500:
        return out.reshape(T, S)
    X = np.clip(plano[ok], -12, 12)
    modelo = IsolationForest(n_estimators=150, contamination=float(cfg.deteccion.contaminacion_if),
                             random_state=0, n_jobs=-1).fit(X)
    punt = -modelo.score_samples(X)
    out[ok] = pd.Series(punt).rank(pct=True).values
    return out.reshape(T, S)
