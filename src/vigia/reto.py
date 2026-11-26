"""Detector de anomalías diarias para el reto de RBE (IndesIAhack 2026).

Unidad: restaurante · canal · día. Para cada día con ventas se estima cuánto «debería» haberse vendido (y cuántos
tickets), se mide la desviación frente a la variabilidad propia de la serie y se descartan los días que el reto
considera explicados (festivos de la provincia, vísperas, fechas especiales, aperturas, cierres, canales pequeños…).

Salida: `anomalias.csv` con el formato del reto (restaurante_id, canal, fecha, tipo, score) más columnas para negocio
(impacto en €, ventas esperadas y explicación).

El problema es retrospectivo (se analiza lo que ya pasó), así que lo esperado de un día puede usar las semanas de
antes y de después: es lo que hace la referencia por vecinos y la validación cruzada por bloques del modelo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import explicados as _explicados
from .config import RAIZ, cargar_config
from .io import Panel, cargar_datos, construir_panel

CANALES = ("sala", "domicilio", "autoking")
FECHAS_FIJAS = {(12, 24), (12, 25), (12, 31), (1, 1), (1, 5), (1, 6)}


# ------------------------------------------------------------------ datos
@dataclass
class Datos:
    fechas: pd.DatetimeIndex
    series: pd.DataFrame          # una fila por serie restaurante|canal, con el maestro del restaurante
    V: np.ndarray                 # ventas (T, S); NaN = sin fila (no se evalúa)
    K: np.ndarray                 # tickets (T, S)
    cal: dict                     # nombre -> (T, S) con el calendario de la provincia de cada serie
    restaurantes: pd.DataFrame
    panel: Panel | None = None    # panel común de io.py (todas las series, TOTAL incluida)
    cols: np.ndarray | None = None  # columnas del panel que son estas series (las entregables)
    cfg: Any = None               # configuración de la carga y de los días explicados

    @property
    def T(self) -> int:
        return len(self.fechas)

    @property
    def S(self) -> int:
        return len(self.series)


def config_datos(directorio: str | Path, cfg: Any = None) -> Any:
    """Configuración de los datos del reto: config/rbe.yaml (carga, calendario por provincia, periodo y reglas de
    días explicados) apuntando a `directorio`. `cfg` se acepta por compatibilidad y no cambia la carga."""
    return cargar_config(RAIZ / "config" / "rbe.yaml", datos={"dir": str(Path(directorio).resolve())})


def _numero(M: np.ndarray) -> np.ndarray:
    return pd.to_numeric(pd.Series(np.asarray(M, dtype=object).ravel()), errors="coerce").fillna(0) \
        .to_numpy().reshape(M.shape).astype(np.int8)


def _texto(M: np.ndarray) -> np.ndarray:
    A = np.asarray(M, dtype=object)
    return np.where(pd.isna(A), "", A).astype(str)


def cargar(directorio: str | Path, cfg: Any = None) -> Datos:
    """Carga los datos del reto con la carga común (io.py, config/rbe.yaml): calendario por fecha y provincia,
    días sin fila vacíos (nunca a cero) y calendario nacional de respaldo para los locales sin maestro. Solo se
    quedan las series que admite la entrega (sala, domicilio y autoking): la serie TOTAL es interna."""
    cfg_d = config_datos(directorio, cfg)
    datos = cargar_datos(cfg_d)
    panel = construir_panel(datos)
    cols = np.flatnonzero(panel.series.entrega.to_numpy())

    # Series y maestro con los nombres que usa el detector (provincia y comunidad vacías si no hay maestro)
    series = panel.series.iloc[cols].reset_index(drop=True).copy()
    series["comunidad_autonoma"] = series["zona"]
    series["primera_venta"], series["ultima_venta"] = series["fecha_apertura"], series["fecha_cierre"]
    for c in ("provincia", "comunidad_autonoma"):
        series[c] = series[c].where(series[c] != "N/D")
    rest = datos["restaurantes"].copy()
    rest["comunidad_autonoma"] = rest["zona"].where(rest["zona"] != "N/D")
    rest["provincia"] = rest["provincia"].where(rest["provincia"] != "N/D")
    rest["primera_venta"], rest["ultima_venta"] = rest["fecha_apertura"], rest["fecha_cierre"]

    # Calendario de la provincia de cada serie, en indicadores 0/1 (respaldo nacional ya resuelto por io.py)
    C = {k: v[:, cols] for k, v in panel.calendario.items()}
    tf, fe = _texto(C["tipo_festivo"]), _texto(C["fecha_especial"])
    out = {"festivo": (tf != "").astype(np.int8),
           "festivo_nacional": (tf == "national_holidays").astype(np.int8),
           "festivo_regional": (tf == "regional_holidays").astype(np.int8),
           "festivo_local": (tf == "local_holidays").astype(np.int8),
           "fecha_especial": (fe != "").astype(np.int8),
           "finde_largo": (_texto(C["fin_de_semana_largo"]) != "").astype(np.int8)}
    for k in ("vispera_festivo", "post_festivo", "puente", "navidad", "semana_santa", "laborable", "periodo_especial"):
        out[k] = _numero(C[k])
    return Datos(fechas=panel.fechas, series=series, V=panel.V[:, cols], K=panel.K[:, cols], cal=out,
                 restaurantes=rest, panel=panel, cols=cols, cfg=cfg_d)


# ------------------------------------------------------------------ días explicados (no pueden ser anomalía)
def _tras(mask_inicio: np.ndarray, dias: int) -> np.ndarray:
    """Marca los `dias` siguientes (incluido) a cada True, por columna."""
    out = np.zeros_like(mask_inicio, dtype=bool)
    T = mask_inicio.shape[0]
    for t, j in zip(*np.nonzero(mask_inicio)):
        out[t:min(T, t + dias), j] = True
    return out


def _antes(mask_fin: np.ndarray, dias: int) -> np.ndarray:
    out = np.zeros_like(mask_fin, dtype=bool)
    for t, j in zip(*np.nonzero(mask_fin)):
        out[max(0, t - dias + 1):t + 1, j] = True
    return out


def dias_explicados(D: Datos, cfg_excl: dict | None = None) -> dict:
    """Máscaras (T, S) de días que el reto considera explicados. Devuelve cada motivo por separado."""
    fechas = D.fechas
    S = D.S
    m = {}
    m["festivo"] = D.cal["festivo"].astype(bool)
    m["vispera_festivo"] = D.cal["vispera_festivo"].astype(bool)
    m["fecha_especial"] = D.cal["fecha_especial"].astype(bool)
    fija = np.array([(f.month, f.day) in FECHAS_FIJAS for f in fechas])
    m["fecha_fija"] = np.repeat(fija[:, None], S, axis=1)

    # Aperturas, altas, cierres, bajas y cierres largos (reformas): las mismas reglas que explicados.py
    cfg = D.cfg if D.cfg is not None else cargar_config(RAIZ / "config" / "rbe.yaml")
    nombres = {"semanas_apertura": "semanas_apertura", "semanas_cierre": "semanas_cierre",
               "cierre_min_dias": "cierre_largo_dias", "margen_cierre": "margen_cierre_dias"}
    cambios = {nombres[k]: v for k, v in (cfg_excl or {}).items() if k in nombres}
    if cambios:
        cfg = cargar_config(RAIZ / "config" / "rbe.yaml", datos=dict(cfg["datos"]),
                            explicados={**dict(cfg.get("explicados") or {}), **cambios})
    ex = _explicados.marcar(D.panel, cfg, con_esperado=False)
    for k in ("apertura", "cierre", "reforma"):
        m[k] = ex.reglas[k][:, D.cols]
    return m


# ------------------------------------------------------------------ referencia por vecinos (mismo día de la semana)
def _mediana_vecinos(Y: np.ndarray, valido: np.ndarray, semanas: int) -> np.ndarray:
    """Para cada día, mediana del mismo día de la semana en ±`semanas` semanas, sin el propio día."""
    T, S = Y.shape
    out = np.full((T, S), np.nan)
    Z = np.where(valido, Y, np.nan)
    for d in range(7):
        filas = np.arange(d, T, 7)
        sub = Z[filas]                                           # (n, S)
        n = len(filas)
        pad = np.full((semanas, S), np.nan)
        ext = np.vstack([pad, sub, pad])
        win = np.lib.stride_tricks.sliding_window_view(ext, 2 * semanas + 1, axis=0)   # (n, S, w)
        win = win.copy()
        win[:, :, semanas] = np.nan                              # sin el propio día
        with np.errstate(all="ignore"):
            med = np.nanmedian(win, axis=2)
            cnt = np.sum(~np.isnan(win), axis=2)
        med[cnt < 3] = np.nan
        out[filas] = med
    return out


def _escala_robusta(R: np.ndarray, valido: np.ndarray, minimo: float) -> np.ndarray:
    """Desviación típica robusta (MAD) de cada serie y día de la semana."""
    T, S = R.shape
    out = np.full((T, S), np.nan)
    X = np.where(valido, R, np.nan)
    for d in range(7):
        filas = np.arange(d, T, 7)
        with np.errstate(all="ignore"):
            med = np.nanmedian(X[filas], axis=0)
            mad = np.nanmedian(np.abs(X[filas] - med), axis=0) * 1.4826
        out[filas] = np.maximum(np.nan_to_num(mad, nan=minimo), minimo)
    return out


@dataclass
class Resultado:
    D: Datos
    esperado_v: np.ndarray        # ventas esperadas (€)
    esperado_k: np.ndarray        # tickets esperados
    zv: np.ndarray                # desviación de ventas en unidades de variabilidad propia
    zk: np.ndarray
    explicado: np.ndarray         # (T, S) bool: día explicado (no puede ser anomalía)
    motivos: dict
    mercado_v: np.ndarray         # desviación común del día (mismo canal) ya descontada
    mercado_k: np.ndarray
    avisos_red: pd.DataFrame = field(default_factory=pd.DataFrame)   # días compartidos: aviso de red
    compartido: np.ndarray | None = None   # (T, S) bool: el local está en una zona con evento general ese día


def referencia(D: Datos, semanas: int = 6, escala_min: float = 0.06, esperado_log: dict | None = None,
               excl_cfg: dict | None = None) -> Resultado:
    """Lo esperado = vecinos del mismo día de la semana (o modelo) + efecto común de ese día en el canal."""
    motivos = dias_explicados(D, excl_cfg)
    calendario = motivos["festivo"] | motivos["vispera_festivo"] | motivos["fecha_especial"] | motivos["fecha_fija"]
    ref_valida = ~calendario & ~np.isnan(D.V)
    lv, lk = np.log1p(D.V), np.log1p(D.K)

    def una(Y, clave):
        base = esperado_log[clave] if esperado_log and clave in esperado_log else _mediana_vecinos(Y, ref_valida & (D.V > 0), semanas)
        R0 = Y - base
        # Efecto común del día por canal: mediana de todas las series del canal (campañas, partidos, apagones…)
        merc = np.zeros_like(Y)
        canal = D.series.canal.values
        for c in np.unique(canal):
            cols = canal == c
            with np.errstate(all="ignore"):
                m = np.nanmedian(np.where(ref_valida[:, cols], R0[:, cols], np.nan), axis=1)
            merc[:, cols] = np.nan_to_num(m)[:, None]
        R = R0 - merc
        esc = _escala_robusta(R, ref_valida, escala_min)
        return base + merc, R / esc, merc

    ev, zv, mv = una(lv, "ventas")
    ek, zk, mk = una(lk, "tickets")
    esperado_v, esperado_k = np.expm1(ev), np.expm1(ek)
    pequeno = (esperado_v < 150) | (esperado_k < 25)
    motivos["canal_pequeno"] = pequeno
    explicado = np.zeros((D.T, D.S), bool)
    for v in motivos.values():
        explicado |= v
    return Resultado(D=D, esperado_v=esperado_v, esperado_k=esperado_k, zv=zv, zk=zk, explicado=explicado,
                     motivos=motivos, mercado_v=mv, mercado_k=mk)


# ------------------------------------------------------------------ alertas
def alertas(res: Resultado, umbral_z: float = 4.0, min_desv: float = 0.30, max_dias_red: float = 0.25) -> pd.DataFrame:
    """Días anómalos: la desviación (en ventas o tickets) supera el umbral y no está explicada.

    - umbral_z: cuántas veces la variabilidad propia de la serie tiene que alejarse.
    - min_desv: desviación mínima en proporción (0.30 = 30 %), para no alertar de lo pequeño.
    - max_dias_red: si ese día se desvía en el mismo sentido más de esta fracción de series, es un evento general.
    """
    D = res.D
    V, K = D.V, D.K
    hay = ~np.isnan(V)
    with np.errstate(all="ignore"):
        rv = V / res.esperado_v - 1
        rk = K / res.esperado_k - 1
    # Se queda la métrica que más se desvía (en unidades de su propia variabilidad)
    usa_k = np.abs(np.nan_to_num(res.zk)) > np.abs(np.nan_to_num(res.zv))
    z = np.where(usa_k, res.zk, res.zv)
    r = np.where(usa_k, rk, rv)
    cand = hay & ~res.explicado & (np.abs(np.nan_to_num(z)) >= umbral_z) & (np.abs(np.nan_to_num(r)) >= min_desv)
    # Días generales: muchas series del mismo canal desviadas a la vez en el mismo sentido
    canal = D.series.canal.values
    for c in np.unique(canal):
        cols = canal == c
        n = hay[:, cols].sum(axis=1).clip(1)
        for signo in (1, -1):
            frac = (cand[:, cols] & (np.sign(z[:, cols]) == signo)).sum(axis=1) / n
            dias = frac > max_dias_red
            cand[np.ix_(dias, cols)] &= ~(np.sign(z[np.ix_(dias, cols)]) == signo)
    t, j = np.nonzero(cand)
    s = D.series.iloc[j]
    impacto = V[t, j] - res.esperado_v[t, j]
    df = pd.DataFrame({
        "restaurante_id": s.restaurante_id.values, "canal": s.canal.values,
        "fecha": D.fechas[t].strftime("%Y-%m-%d"),
        "tipo": np.where(z[t, j] < 0, "caida", "subida"),
        "score": np.abs(z[t, j]),
        "metrica": np.where(usa_k[t, j], "tickets", "ventas"),
        "desviacion_pct": np.round(r[t, j] * 100, 1),
        "ventas": np.round(V[t, j], 2), "ventas_esperadas": np.round(res.esperado_v[t, j], 2),
        "tickets": K[t, j], "tickets_esperados": np.round(res.esperado_k[t, j], 1),
        "impacto_estimado_eur": np.round(impacto, 2),
        "z_ventas": np.round(res.zv[t, j], 2), "z_tickets": np.round(res.zk[t, j], 2),
    })
    return df.sort_values("score", ascending=False).reset_index(drop=True)


# Umbrales de la definición: viven en config/rbe.yaml (bloque `reto`) y los elige `vigia calibrar`
UMBRALES = dict(cargar_config(RAIZ / "config" / "rbe.yaml")["reto"])
UMBRAL_Z = float(UMBRALES["umbral_z"])                  # veces la variabilidad propia de la serie
BANDA_PCT = float(UMBRALES["banda_pct"])                # |real / esperado − 1| a partir del que el cambio importa
NEUTRO_COMUNIDAD = float(UMBRALES["neutro_comunidad"])  # día compartido: parte de los locales de una comunidad…
NEUTRO_ESPANA = float(UMBRALES["neutro_espana"])        # …o de toda España
NEUTRO_MIN_LOCALES = int(UMBRALES["neutro_min_locales"])
SEMANAS = int(UMBRALES["semanas"])                      # semanas previas con las que se calcula lo esperado
MIN_SEMANAS = int(UMBRALES["min_semanas"])
VENTANA_ESCALA = UMBRALES.get("ventana_escala") or None # días para medir la variabilidad (None: todo el histórico)


def _mediana_previa(Y: np.ndarray, valido: np.ndarray, semanas: int, minimo: int) -> np.ndarray:
    """Mediana del mismo día de la semana en las `semanas` anteriores (solo pasado, días válidos)."""
    T, S = Y.shape
    Z = np.where(valido, Y, np.nan)
    pila = np.stack([np.vstack([np.full((7 * k, S), np.nan), Z[:-7 * k]]) for k in range(1, semanas + 1)])
    with np.errstate(all="ignore"):
        med = np.nanmedian(pila, axis=0)
    med[np.sum(~np.isnan(pila), axis=0) < minimo] = np.nan
    return med


def referencia_historica(D: Datos, semanas: int = SEMANAS, min_semanas: int = MIN_SEMANAS, excl_cfg: dict | None = None,
                         escala_tipo: str = "iqr", ventana_escala: int | None = VENTANA_ESCALA) -> Resultado:
    """Esperado = mediana del mismo día de la semana en las semanas previas × evolución de la cadena ese día.

    La evolución de la cadena es la mediana, entre todos los restaurantes con ese canal, del cociente
    real / mediana previa: recoge campañas, festivos nacionales y cambios de tendencia de todo el conjunto.
    Solo se usa el pasado (los días explicados no cuentan como referencia). La variabilidad de cada serie se
    mide con el rango intercuartílico de su desviación logarítmica en días normales (robusto a los atípicos).
    """
    motivos = dias_explicados(D, excl_cfg)
    hay = ~np.isnan(D.V)
    explicado = np.zeros((D.T, D.S), bool)
    for v in motivos.values():
        explicado |= v
    normal = hay & ~explicado
    canal = D.series.canal.values

    def una(Y):
        M = _mediana_previa(Y, normal, semanas, min_semanas)
        F = np.ones_like(Y)
        with np.errstate(all="ignore"):
            for c in np.unique(canal):
                cols = canal == c
                F[:, cols] = np.nanmedian(np.where(normal[:, cols], Y[:, cols] / M[:, cols], np.nan), axis=1)[:, None]
            E = M * F
            L = np.log(Y / E)
        return E, L, np.log(F)

    ev, lv, mv = una(D.V)
    ek, lk, mk = una(D.K)
    base = normal & np.isfinite(lv) & np.isfinite(lk)

    def escala(L):
        X = np.where(base, L, np.nan)
        if ventana_escala:                       # solo los días anteriores: no mira al futuro
            r = pd.DataFrame(X).shift(1).rolling(int(ventana_escala), min_periods=56)
            return ((r.quantile(0.75) - r.quantile(0.25)) / 1.349).to_numpy()
        with np.errstate(all="ignore"):
            if escala_tipo == "iqr":
                q1, q3 = np.nanpercentile(X, [25, 75], axis=0)
                return (q3 - q1) / 1.349
            med = np.nanmedian(X, axis=0)
            return np.nanmedian(np.abs(X - med), axis=0) * 1.4826

    with np.errstate(all="ignore"):
        zv, zk = lv / escala(lv), lk / escala(lk)
    motivos["canal_pequeno"] = hay & ~((ev >= 150) & (ek >= 25))
    explicado |= motivos["canal_pequeno"]
    return Resultado(D=D, esperado_v=ev, esperado_k=ek, zv=zv, zk=zk, explicado=explicado,
                     motivos=motivos, mercado_v=mv, mercado_k=mk)




def alertas_historicas(res: Resultado, umbral_z: float = UMBRAL_Z,
                       banda: tuple = (1 - BANDA_PCT, 1 + BANDA_PCT),
                       frac_comunidad: float = NEUTRO_COMUNIDAD, frac_espana: float = NEUTRO_ESPANA,
                       min_comunidad: int = NEUTRO_MIN_LOCALES) -> pd.DataFrame:
    """Anomalía: un cambio material (fuera de la banda de ±BANDA_PCT) que además es extremo para esa serie
    (varias veces su variabilidad habitual). Los días en que se desvía a la vez una parte grande de los locales
    de una comunidad o de España son eventos generales (neutros: Fallas, DANA, apagón…) y no se alertan."""
    D = res.D
    V, K = D.V, D.K
    hay = ~np.isnan(V)
    with np.errstate(all="ignore"):
        rv, rk = V / res.esperado_v, K / res.esperado_k
        cv = ((rv < banda[0]) | (rv > banda[1])) & (np.abs(res.zv) > umbral_z)
        ck = ((rk < banda[0]) | (rk > banda[1])) & (np.abs(res.zk) > umbral_z)
    cand = hay & ~res.explicado & (cv | ck)
    # Días neutros: muchos restaurantes desviados a la vez (Fallas, DANA, apagón, finales…)
    rest = D.series.restaurante_id.values
    com = D.restaurantes.set_index("restaurante_id").comunidad_autonoma.reindex(rest).fillna("?").values
    neutro = np.zeros(D.T, bool)
    neutro_com = {}
    t_c, j_c = np.nonzero(cand)
    dfc = pd.DataFrame({"t": t_c, "r": rest[j_c], "c": com[j_c]}).drop_duplicates(["t", "r"])
    por_dia = dfc.groupby("t").r.size()
    neutro[por_dia.index[por_dia >= max(frac_espana * len(np.unique(rest)), min_comunidad)].values] = True
    pc = dfc.groupby(["t", "c"]).size()
    tam = pd.Series(rest).groupby(com).nunique()
    lim = np.maximum(frac_comunidad * tam.reindex(pc.index.get_level_values(1)).values, min_comunidad)
    for (t, c) in pc.index[pc.values >= lim]:
        neutro_com.setdefault(c, []).append(t)
    res.avisos_red = _avisos_red(res, cand, neutro, neutro_com, rest, com, cv, ck)
    compartido = np.zeros((D.T, D.S), bool)
    compartido[neutro] = True
    for c, ts in neutro_com.items():
        compartido[np.ix_(np.array(ts), com == c)] = True
    res.compartido = compartido
    cand &= ~compartido
    usa_k = ck & (~cv | (np.abs(np.nan_to_num(res.zk)) > np.abs(np.nan_to_num(res.zv))))
    z = np.where(usa_k, res.zk, res.zv)
    t, j = np.nonzero(cand)
    s = D.series.iloc[j]
    r = np.where(usa_k, rk, rv)[t, j] - 1
    ambas = cv[t, j] & ck[t, j]
    df = pd.DataFrame({
        "restaurante_id": s.restaurante_id.values, "canal": s.canal.values,
        "fecha": D.fechas[t].strftime("%Y-%m-%d"),
        "tipo": np.where(z[t, j] < 0, "caida", "subida"),
        "score": np.round(np.abs(z[t, j]), 3),
        "metrica": np.where(ambas, "ventas_y_tickets", np.where(usa_k[t, j], "tickets", "ventas")),
        "desviacion_pct": np.round(r * 100, 1),
        "ventas": np.round(V[t, j], 2), "ventas_esperadas": np.round(res.esperado_v[t, j], 2),
        "tickets": K[t, j], "tickets_esperados": np.round(res.esperado_k[t, j], 1),
        "impacto_estimado_eur": np.round(V[t, j] - res.esperado_v[t, j], 2),
        "z_ventas": np.round(res.zv[t, j], 2), "z_tickets": np.round(res.zk[t, j], 2),
    })
    return df.sort_values("score", ascending=False).reset_index(drop=True)


def _avisos_red(res: Resultado, cand: np.ndarray, neutro: np.ndarray, neutro_com: dict, rest: np.ndarray,
                com: np.ndarray, cv: np.ndarray, ck: np.ndarray) -> pd.DataFrame:
    """Un día compartido no es una alerta de cada local: es un aviso de red (España o una comunidad)."""
    D = res.D
    z = np.where(np.abs(np.nan_to_num(res.zk)) > np.abs(np.nan_to_num(res.zv)), res.zk, res.zv)
    filas = []

    def una(t: int, ambito: str, cols: np.ndarray):
        sel = cand[t, cols]
        if not sel.any():
            return
        zz = z[t, cols][sel]
        caen = int((zz < 0).sum())
        n_loc = len(np.unique(rest[cols][sel]))
        total = len(np.unique(rest[cols]))
        sentido = "caen" if caen >= len(zz) - caen else "suben"
        filas.append({"fecha": D.fechas[t].strftime("%Y-%m-%d"), "ambito": ambito, "sentido": sentido,
                      "locales": n_loc, "locales_ambito": total,
                      "aviso": f"Día compartido: {n_loc} de {total} restaurantes de {ambito} {sentido} a la vez. "
                               "Es un evento general, no una alerta de cada local."})

    todos = np.arange(D.S)
    for t in np.flatnonzero(neutro):
        una(int(t), "España", todos)
    for c, ts in neutro_com.items():
        cols = np.flatnonzero(com == c)
        nombre = str(c).replace("-", " ").title()
        for t in ts:
            if not neutro[t]:
                una(int(t), nombre, cols)
    return pd.DataFrame(filas, columns=["fecha", "ambito", "sentido", "locales", "locales_ambito", "aviso"]) \
        .sort_values(["fecha", "ambito"]).reset_index(drop=True)


def grupos_ultimo_dia(res: Resultado, a: pd.DataFrame, cfg=None) -> dict:
    """Patrones en varios locales del último día para el HTML que se abre sin servidor. No toca la entrega."""
    from . import contrato, grupos

    D = res.D
    dia = D.fechas[-1].strftime("%Y-%m-%d")
    p = (cfg if cfg is not None else cargar_config()).get("grupos", {})
    al = a.rename(columns={"impacto_estimado_eur": "impacto_eur"})
    al = al.assign(alerta_id=[contrato.alerta_id(r, c, f) for r, c, f in zip(al.restaurante_id, al.canal, al.fecha)])
    rest = D.restaurantes.rename(columns={"comunidad_autonoma": "comunidad"})
    vivos = ~np.isnan(D.V[-1])
    activos = pd.DataFrame({"restaurante_id": D.series.restaurante_id.values[vivos], "canal": D.series.canal.values[vivos]})
    return {"grupos": grupos.agrupar(al, rest, activos, dia, cfg),
            "grupos_umbral": {"grande_eur_local": float(p.get("grande_eur_local", 1000))}}


def contexto_previo(res: Resultado, df: pd.DataFrame, dias: int = 14, umbral: float = 0.10,
                    minimo: int = 5) -> pd.DataFrame:
    """Añade a cada alerta si la serie «ya venía bajando o subiendo» en los `dias` anteriores: la mediana de su
    desviación frente a lo esperado en los días normales previos. Así un nivel nuevo no se confunde con un día raro."""
    D = res.D
    if df.empty:
        return df.assign(tendencia_previa_pct=pd.Series(dtype=float), contexto=pd.Series(dtype=str))
    normal = ~np.isnan(D.V) & ~res.explicado
    with np.errstate(all="ignore"):
        L = np.where(normal, np.log(D.V / res.esperado_v), np.nan)
    previa = pd.DataFrame(L).rolling(dias, min_periods=minimo).median().shift(1).to_numpy()
    pos_t = {f: i for i, f in enumerate(D.fechas.strftime("%Y-%m-%d"))}
    pos_j = {(r, c): j for j, (r, c) in enumerate(zip(D.series.restaurante_id, D.series.canal))}
    t = df.fecha.map(pos_t).to_numpy()
    j = np.array([pos_j[(r, c)] for r, c in zip(df.restaurante_id, df.canal)])
    pct = np.round(np.expm1(previa[t, j]) * 100, 1)
    ctx = np.where(pct <= -umbral * 100, "Ya venía bajando: " + np.abs(pct).astype(str) + " % por debajo de lo "
                   f"esperado en los {dias} días anteriores",
                   np.where(pct >= umbral * 100, "Ya venía subiendo: " + pct.astype(str) + " % por encima de lo "
                            f"esperado en los {dias} días anteriores", ""))
    return df.assign(tendencia_previa_pct=pct, contexto=ctx)


# Días del calendario que no se excluyen pero conviene mencionar (los festivos, vísperas y fechas especiales
# ya son días explicados y nunca llegan a alerta)
CALENDARIO_AVISO = {"puente": "puente", "post_festivo": "día después de festivo", "finde_largo": "fin de semana largo",
                    "navidad": "periodo de Navidad", "semana_santa": "Semana Santa",
                    "periodo_especial": "periodo especial"}


def contexto_dia(res: Resultado, df: pd.DataFrame, minimo: int = 3) -> pd.DataFrame:
    """Lo que necesita la explicación de cada alerta diaria, calculado una vez y guardado en columnas:

    - tickets_pct, ticket_medio_pct y palanca: si cambia el número de tickets, el ticket medio o ambos.
    - cadena_pct: cuánto se movió ese día toda la cadena en ese canal (ya está descontado en lo esperado).
    - comparables_pct y comparables_n: mediana de la desviación de los demás restaurantes de la misma
      comunidad con ese canal, ese día (solo si hay al menos `minimo` con un día normal).
    - red_misma_direccion y red_comunidad: cuántos restaurantes de la comunidad tienen alerta ese día en el
      mismo sentido y cuántos hay.
    - calendario: puente, fin de semana largo, Navidad… si coincide con alguno.
    - otros_canales: los demás canales del mismo local con alerta ese día, con su desviación.
    """
    vacio = {"tickets_pct": float, "ticket_medio_pct": float, "palanca": str, "cadena_pct": float,
             "comparables_pct": float, "comparables_n": int, "red_misma_direccion": int, "red_comunidad": int,
             "calendario": str, "otros_canales": str, "provincia": str, "comunidad": str}
    if df.empty:
        return df.assign(**{k: pd.Series(dtype=v) for k, v in vacio.items()})
    D = res.D
    out = df.copy()
    pos_t = {f: i for i, f in enumerate(D.fechas.strftime("%Y-%m-%d"))}
    pos_j = {(r, c): j for j, (r, c) in enumerate(zip(D.series.restaurante_id, D.series.canal))}
    t = out.fecha.map(pos_t).to_numpy()
    j = np.array([pos_j[(r, c)] for r, c in zip(out.restaurante_id, out.canal)])

    # Palanca con las mismas cifras de la alerta: ventas = tickets × ticket medio
    with np.errstate(all="ignore"):
        tk = out.tickets.astype(float) / out.tickets_esperados.astype(float) - 1
        vt = out.ventas.astype(float) / out.ventas_esperadas.astype(float) - 1
        tm = (1 + vt) / (1 + tk) - 1
    out["tickets_pct"] = np.round(tk * 100, 1)
    out["ticket_medio_pct"] = np.round(tm * 100, 1)
    # Se comparan en proporción (logaritmo): pasar de 170 tickets a 1 pesa más que un ticket medio que se triplica
    with np.errstate(all="ignore"):
        a_tk = np.abs(np.log1p(tk).replace([np.inf, -np.inf], np.nan).fillna(0))
        a_tm = np.abs(np.log1p(tm).replace([np.inf, -np.inf], np.nan).fillna(0))
    out["palanca"] = np.select([a_tk >= 2 * a_tm, a_tm >= 2 * a_tk], ["tickets", "ticket_medio"], default="ambos")

    # Movimiento de toda la cadena en ese canal ese día (factor común de la referencia)
    out["cadena_pct"] = np.round(np.expm1(res.mercado_v[t, j]) * 100, 1)

    # Restaurantes comparables: misma comunidad y canal, sin contar el propio local, en días normales
    s = D.series
    com = s.comunidad_autonoma.fillna("").to_numpy()
    canal = s.canal.to_numpy()
    rest = s.restaurante_id.to_numpy()
    normal = ~np.isnan(D.V) & ~res.explicado
    with np.errstate(all="ignore"):
        L = np.where(normal, np.log(D.V / res.esperado_v), np.nan)
    grupos = {}
    for k, (c, ch) in enumerate(zip(com, canal)):
        if c:
            grupos.setdefault((c, ch), []).append(k)
    comp_pct, comp_n = [], []
    for tt, jj in zip(t, j):
        cols = [k for k in grupos.get((com[jj], canal[jj]), []) if rest[k] != rest[jj]]
        x = L[tt, cols] if cols else np.array([])
        x = x[np.isfinite(x)]
        comp_n.append(int(len(x)))
        comp_pct.append(round(float(np.expm1(np.median(x)) * 100), 1) if len(x) >= minimo else np.nan)
    out["comparables_pct"] = comp_pct
    out["comparables_n"] = comp_n

    # Movimiento de la red: cuántos locales de la comunidad tienen alerta ese día en el mismo sentido
    loc_com = pd.Series(com, index=rest).groupby(level=0).first()
    out["comunidad"] = out.restaurante_id.map(loc_com).fillna("")
    out["provincia"] = out.restaurante_id.map(pd.Series(s.provincia.to_numpy(), index=rest).groupby(level=0).first()) \
        .fillna("")
    tam = loc_com[loc_com != ""].groupby(loc_com[loc_com != ""]).size()
    misma = out.groupby(["comunidad", "fecha", "tipo"]).restaurante_id.transform("nunique")
    out["red_misma_direccion"] = np.where(out.comunidad != "", misma, 0).astype(int)
    out["red_comunidad"] = out.comunidad.map(tam).fillna(0).astype(int)

    # Calendario que no excluye el día pero conviene tener presente
    out["calendario"] = [", ".join(n for k, n in CALENDARIO_AVISO.items() if k in D.cal and D.cal[k][tt, jj] > 0)
                         for tt, jj in zip(t, j)]

    # Otros canales del mismo local con alerta ese día
    clave = out.restaurante_id + "|" + out.fecha
    por_dia = {k: list(zip(g.canal, g.desviacion_pct)) for k, g in out.groupby(clave)}
    out["otros_canales"] = [", ".join(f"{c} ({p:+.0f} %)".replace("-", "−") for c, p in por_dia[k] if c != ch)
                            for k, ch in zip(clave, out.canal)]
    return out


def explicar(df: pd.DataFrame) -> pd.Series:
    """Explicación breve de cada alerta (canal, día, desviación, lo esperado e impacto): ver explain.breve_diaria."""
    from . import explain
    return pd.Series([explain.breve_diaria(r) for r in df.to_dict("records")], index=df.index, dtype=object)


# Nombres de columna de anomalias.csv (dentro del código se usan los de la izquierda)
NOMBRES_ENTREGA = {"metrica": "magnitud", "ventas_esperadas": "ventas_referencia", "tickets_esperados": "tickets_referencia"}


def escribir_entrega(df: pd.DataFrame, ruta: str | Path) -> Path:
    """anomalias.csv: las columnas del reto, las cifras de negocio, la explicación breve, la recomendación y el
    detalle ampliado (si no vienen ya, se redactan aquí)."""
    from . import explain
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    out["score"] = out["score"].round(4)
    if not {"explicacion", "recomendacion", "detalle"} <= set(out.columns):
        out = explain.anotar_diarias(out, SEMANAS)
    out.rename(columns=NOMBRES_ENTREGA).to_csv(ruta, index=False, encoding="utf-8")
    return ruta


# ------------------------------------------------------------------ calibración sin etiquetas: anomalías inyectadas
def inyectar(D: Datos, n: int = 3000, semilla: int = 0, excluir: np.ndarray | None = None):
    """Copia de los datos con anomalías artificiales (caídas y subidas de 1 a 3 días en un canal)."""
    rng = np.random.default_rng(semilla)
    V, K = D.V.copy(), D.K.copy()
    hay = ~np.isnan(V)
    posibles = hay & (V > 300)
    if excluir is not None:
        posibles &= ~excluir
    t_idx, j_idx = np.nonzero(posibles)
    elegidos = rng.choice(len(t_idx), size=n, replace=False)
    etiquetas = []
    for e in elegidos:
        t, j = t_idx[e], j_idx[e]
        dur = rng.choice([1, 1, 1, 2, 3])
        tipo = rng.choice(["caida", "subida"])
        f = rng.uniform(0.25, 0.65) if tipo == "caida" else rng.uniform(1.5, 2.6)
        sobre_k = rng.random() < 0.2                  # a veces solo cambian los tickets
        for dt in range(dur):
            tt = t + dt
            if tt >= D.T or not posibles[tt, j]:
                break
            if sobre_k:
                K[tt, j] = max(1, round(K[tt, j] * f))
            else:
                V[tt, j] *= f
                K[tt, j] = max(1, round(K[tt, j] * (f ** 0.8)))
            etiquetas.append((tt, j, tipo))
    D2 = Datos(fechas=D.fechas, series=D.series, V=V, K=K, cal=D.cal, restaurantes=D.restaurantes,
               panel=D.panel, cols=D.cols, cfg=D.cfg)
    etiq = pd.DataFrame(etiquetas, columns=["t", "j", "tipo"]).drop_duplicates(["t", "j"])
    return D2, etiq


def puntuar(alert: pd.DataFrame, D: Datos, etiq: pd.DataFrame) -> dict:
    """F1 con tipo frente a las anomalías inyectadas (las anomalías reales cuentan como falsos positivos)."""
    clave = {(D.series.restaurante_id.iloc[j], D.series.canal.iloc[j], D.fechas[t].strftime("%Y-%m-%d")): tipo
             for t, j, tipo in etiq[["t", "j", "tipo"]].itertuples(index=False)}
    ok = sum(clave.get((a.restaurante_id, a.canal, a.fecha)) == a.tipo for a in alert.itertuples())
    p = ok / max(len(alert), 1)
    r = ok / max(len(clave), 1)
    return {"alertas": len(alert), "aciertos": ok, "precision": p, "recall": r, "f1": 2 * p * r / max(p + r, 1e-9)}


# ------------------------------------------------------------------ ejecución completa
def ejecutar(directorio: str | Path, salida: str | Path = "outputs", usar_modelo: bool = True,
             umbral_z: float = UMBRAL_Z, grupos: int = 4, arboles: int = 300, umbral_prob: float = 0.5,
             verbose: bool = True, cfg=None) -> dict:
    """Carga, calcula lo esperado, detecta y escribe anomalias.csv.

    1. Definición (regla): esperado = mediana de las semanas previas × evolución de la cadena; anomalía =
       cambio material y extremo para la serie, fuera de días explicados y de eventos generales. Etiqueta los datos.
    2. Clasificador XGBoost (`clasificador.py`) entrenado con esas etiquetas y validación cruzada por bloques:
       cada día lo decide un modelo que no ha visto su bloque. Las alertas son los días con probabilidad
       ≥ umbral_prob y el score es esa probabilidad. Sin modelo (`usar_modelo=False`) se entrega la regla.
    """
    import time

    def log(msg):
        if verbose:
            print(msg, flush=True)

    t0 = time.time()
    D = cargar(directorio, cfg)
    log(f"Datos: {D.S} series (restaurante·canal) × {D.T} días · {int((~np.isnan(D.V)).sum()):,} días con ventas")
    res = referencia_historica(D)
    a = alertas_historicas(res, umbral_z=umbral_z)
    log(f"Definición: {len(a):,} anomalías [{time.time() - t0:.0f} s]")
    importancia = None
    if usar_modelo and len(a):
        from . import clasificador
        log("Entrenando el clasificador XGBoost con la definición (validación cruzada por bloques)…")
        det = clasificador.detectar(D, grupos=grupos, arboles=arboles, umbral=umbral_prob, verbose=verbose)
        k = ["restaurante_id", "canal", "fecha"]
        regla = set(map(tuple, a[k].values))
        a = clasificador.alertas(D, det, umbral_prob)
        # Paso 4: un evento general (se mueve a la vez buena parte de la comunidad o de España) no es una alerta
        # de cada local, sino un aviso de red (avisos_red.csv). El modelo no extrapola a eventos mayores que los
        # que vio al entrenar (p. ej. el apagón del 28/04/2025), así que el filtro se aplica también a su salida.
        sid = {s_: i for i, s_ in enumerate(D.series.serie_id)}
        fid = {f_.strftime("%Y-%m-%d"): i for i, f_ in enumerate(D.fechas)}
        tt = np.array([fid[f_] for f_ in a.fecha], dtype=int)
        jj = np.array([sid[f"{r_}|{c_}"] for r_, c_ in zip(a.restaurante_id, a.canal)], dtype=int)
        en_red = res.compartido[tt, jj] if len(a) else np.zeros(0, bool)
        a = a[~en_red].reset_index(drop=True)
        a["cumple_definicion"] = [tuple(x) in regla for x in a[k].values]
        importancia = clasificador.importancia(det)
        log(f"XGBoost: {len(a):,} alertas ({int(a.cumple_definicion.sum()):,} coinciden con la definición); "
            f"{int(en_red.sum()):,} pasan a avisos de red por ser días de evento general")
    # Solo el periodo evaluado según el enunciado (julio de 2023 sirve de histórico) y el contexto de cada alerta
    p_exp = dict(D.cfg.get("explicados") or {}) if D.cfg is not None else {}
    if len(a):
        f = pd.to_datetime(a.fecha)
        if p_exp.get("periodo_inicio"):
            a = a[f >= pd.Timestamp(p_exp["periodo_inicio"])]
            f = pd.to_datetime(a.fecha)
        if p_exp.get("periodo_fin"):
            a = a[f <= pd.Timestamp(p_exp["periodo_fin"])]
        a = a.reset_index(drop=True)
    from . import explain
    a = explain.anotar_diarias(contexto_dia(res, contexto_previo(res, a)), SEMANAS)
    out = Path(salida)
    ruta = escribir_entrega(a, out / "anomalias.csv")
    res.avisos_red.to_csv(out / "avisos_red.csv", index=False, encoding="utf-8")
    log(f"Avisos de red (días compartidos): {len(res.avisos_red):,}")
    if importancia is not None:
        importancia.to_csv(out / "importancia_variables.csv", index=False)
    # Lo que necesita la web: se calcula aquí una vez y `vigia servir` solo lo lee
    import json
    from . import reto_web, web
    from .montaje import datos_autonomos
    ep = reto_web.episodios(res, a, cfg)
    mapa = json.loads((web.WEB / "mapa.json").read_text(encoding="utf-8"))
    front = reto_web.datos_front(res, ep, importancia, mapa)
    front.update(grupos_ultimo_dia(res, a, cfg))
    # Tipos para negocio: días atípicos (estos episodios), cambios de nivel y de tendencia y movimientos de zona.
    # Los cambios y zonas activos van también a la app (front["tipos"])
    from . import tipos
    cfg_t = D.cfg if D.cfg is not None else cargar_config(RAIZ / "config" / "rbe.yaml")
    tabla, front["tipos"] = tipos.calcular(cfg_t, panel=D.panel, episodios_dia=ep, con_app=True)
    tabla.to_csv(out / "tipos_alerta.csv", index=False, encoding="utf-8")
    log("Tipos: " + ", ".join(f"{k} {v['episodios']:,}" for k, v in tipos.resumen(tabla).items())
        + f" → {out / 'tipos_alerta.csv'}")
    reto_web.guardar(out, ep, front)
    from . import salida_app
    salida_app.guardar(res, a, out / "rbe", tipos=tabla)  # lo que lee la API de `vigia servir`: las mismas alertas
    html = out / "vigia_app.html"
    html.write_text(web.construir_html(datos_autonomos(front)), encoding="utf-8")
    log(f"{len(ep):,} episodios para la web → {html}")
    log(f"{len(a):,} alertas ({(a.tipo == 'caida').sum():,} caídas, {(a.tipo == 'subida').sum():,} subidas) "
        f"→ {ruta}  [{time.time() - t0:.0f} s]")
    return {"datos": D, "resultado": res, "alertas": a, "episodios": ep, "importancia": importancia, "ruta": ruta}
