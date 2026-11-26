"""Tipos de alerta para negocio: día atípico, cambio de nivel, cambio de tendencia y movimiento de zona.

    vigia tipos                 # calcula los cuatro tipos -> outputs/tipos_alerta.csv
    vigia tipos --banco         # mide los cambios con escalones, rampas y zonas inyectados -> outputs/rbe/banco_tipos.json

`anomalias.csv` (la entrega, por restaurante · canal · día) no cambia. Esto es la capa para negocio:

| Tipo | Qué es | Cómo se detecta |
|---|---|---|
| Día atípico | Uno o pocos días muy fuera de lo esperado | Las alertas diarias de `reto.py` agrupadas en episodios |
| Cambio de nivel | Escalón que se queda: desde un día concreto el local vende a otro nivel | CUSUM vía rápida |
| Cambio de tendencia | Se aleja poco a poco, semana tras semana | CUSUM vía lenta; la desviación crece tras empezar |
| Movimiento de zona | Una comunidad entera se desvía varias semanas | Ventas de la comunidad frente a lo esperado, por semanas |

Los cambios usan el patrón esperado causal de `baseline.py` (solo el pasado de cada día, como `vigia hoy`) y el
acumulador CUSUM de `detect.py`. Con datos reales hay un paso más: **se descuenta la estacionalidad propia de cada
local**, es decir, cuánto se desviaba ese mismo local en esas mismas semanas del año anterior. Sin ese paso, el verano
de un local de playa o el curso escolar de uno junto a una universidad salen como cambios de tendencia cada año.
Por eso el primer año de cada serie no se evalúa.

Lo esperado ya descuenta el movimiento de toda la red (comparables país · canal): un cambio de la red entera no sale
como cambio de cada local ni como movimiento de zona. Un cambio de un local dentro de un movimiento de su comunidad,
del mismo signo, se marca con `en_zona` para no contarlo dos veces.
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from . import baseline, detect
from .config import RAIZ, Cfg, cargar_config
from .io import Panel, cargar_datos, construir_panel

TIPOS = ("dia_atipico", "cambio_nivel", "cambio_tendencia", "movimiento_zona")
COLUMNAS = ["tipo_alerta", "ambito", "restaurante_id", "canal", "comunidad", "provincia", "direccion",
            "fecha_inicio", "fecha_aviso", "fecha_fin", "dias", "estado", "desviacion_pct", "impacto_eur",
            "locales", "en_zona"]


# ------------------------------------------------------------------ patrón esperado
def _entregables(panel: Panel) -> Panel:
    from .simulacion import _entregables as ent
    return ent(panel)


def ajuste(cfg: Cfg, panel: Panel | None = None) -> tuple[Panel, baseline.Ajuste, Cfg]:
    """Panel de las series entregables y patrón esperado causal de las ventas (el mismo de `vigia hoy`)."""
    panel = _entregables(panel if panel is not None else construir_panel(cargar_datos(cfg)))
    diario = Cfg({**cfg, "baseline": {**cfg.baseline, "diario": True}})
    corte = diario.get("simulacion", {}).get("fecha_corte_calendario")
    return panel, baseline.ajustar_metrica(panel.V, panel, diario, corte), diario


def _hace_un_ano(e: np.ndarray, dias: int, semi: int) -> np.ndarray:
    """Desviación de cada serie en las mismas fechas del año anterior: mediana de ±semi días en t − dias."""
    m = pd.DataFrame(e).rolling(2 * semi + 1, center=True, min_periods=max(3, semi)).median().to_numpy()
    out = np.full_like(e, np.nan)
    out[dias:] = m[:-dias]
    return out


def sin_estacionalidad(aj: baseline.Ajuste, c: Cfg) -> tuple[baseline.Ajuste, np.ndarray]:
    """Descuenta a cada día la desviación del mismo local un año antes. Sin año previo, el día no se evalúa.
    Devuelve el ajuste corregido y el esperado corregido (en euros)."""
    dias, semi = int(c.estacional_dias), int(c.estacional_semiventana)
    el_prev, er_prev = _hace_un_ano(aj.e_lento, dias, semi), _hace_un_ano(aj.e_rapido, dias, semi)
    el, er = aj.e_lento - el_prev, aj.e_rapido - er_prev
    with np.errstate(divide="ignore", invalid="ignore"):
        corr = replace(aj, e_lento=el, e_rapido=er, z_lento=el / aj.s_lento, z_rapido=er / aj.s_rapido)
    return corr, aj.esp_lento * np.exp(el_prev)


# ------------------------------------------------------------------ cambios de nivel y de tendencia
def _parametros(cfg: Cfg) -> Cfg:
    return Cfg({**cfg.deteccion, **cfg.tipos.cambios})


def episodios_cambio(aj: baseline.Ajuste, d: Cfg, series: list[int] | None = None) -> pd.DataFrame:
    """Episodios de cambio sostenido (t_ini, t_det, t_fin, signo, tipo) de cada serie, con el CUSUM de `detect.py`."""
    filas = []
    for j in (range(aj.y.shape[1]) if series is None else series):
        if np.all(np.isnan(aj.z_rapido[:, j])):
            continue
        eps = detect._fusionar_continuaciones(detect._cambios_serie(aj, j, d), int(d.dias_continuacion))
        previos: list[dict] = []
        for ep in eps:
            # Tras un cambio temporal, lo esperado queda contaminado: la vuelta a lo normal parece un cambio del
            # signo contrario. Es una recuperación, no una alerta (la misma regla que detect.detectar)
            vuelta = any(p["signo"] == -ep["signo"] and 0 <= ep["t_ini"] - p["t_fin"] <= int(d.dias_vuelta)
                         for p in previos)
            previos.append(ep)
            if vuelta:
                continue
            tipo = detect._clasificar_cambio(ep, aj.e_lento[:, j], float(d.forma_tendencia))
            filas.append({"j": j, "tipo": tipo, "signo": int(ep["signo"]), "t_ini": int(ep["t_ini"]),
                          "t_det": int(ep["t_det"]), "t_fin": int(ep["t_fin"]),
                          "abierta": ep["motivo_cierre"] == "abierta"})
    return pd.DataFrame(filas, columns=["j", "tipo", "signo", "t_ini", "t_det", "t_fin", "abierta"])


def cambios(panel: Panel, aj: baseline.Ajuste, esp: np.ndarray, cfg: Cfg) -> pd.DataFrame:
    """Cambios de nivel y de tendencia, una fila por episodio, en el formato común de los tipos."""
    ep = episodios_cambio(aj, _parametros(cfg))
    T = len(panel.fechas)
    filas = []
    for e in ep.itertuples(index=False):
        s = panel.series.iloc[e.j]
        tramo = slice(e.t_ini, e.t_fin + 1)
        v, x = panel.V[tramo, e.j], esp[tramo, e.j]
        ok = np.isfinite(v) & np.isfinite(x)
        ult = aj.e_lento[max(e.t_ini, e.t_fin - 13):e.t_fin + 1, e.j]
        ult = ult[np.isfinite(ult)]
        filas.append({
            "tipo_alerta": e.tipo, "ambito": "local", "restaurante_id": s.restaurante_id, "canal": s.canal,
            "comunidad": s.zona, "provincia": s.provincia, "direccion": "caida" if e.signo < 0 else "subida",
            "t_ini": e.t_ini, "t_det": e.t_det, "t_fin": e.t_fin,
            "estado": "abierta" if e.abierta or e.t_fin >= T - 1 else "cerrada",
            "desviacion_pct": round(float(np.expm1(np.median(ult))) * 100, 1) if len(ult) else None,
            "impacto_eur": round(float((v[ok] - x[ok]).sum()), 2), "locales": 1,
        })
    return _formato(pd.DataFrame(filas), panel)


# ------------------------------------------------------------------ movimiento de zona
def zonas(panel: Panel, aj: baseline.Ajuste, esp: np.ndarray, cfg: Cfg) -> pd.DataFrame:
    """Comunidades enteras desviadas varias semanas seguidas.

    Por semanas (bloques de 7 días que terminan el último día con datos) se suman las ventas y lo esperado de todos
    los locales de la comunidad en los días comparables. La desviación de la semana es log(ventas / esperado).
    Lo esperado ya lleva el movimiento de toda la red y la estacionalidad propia de cada local, así que lo que queda
    es lo específico de la comunidad. Hay movimiento si la desviación supera el mínimo, con el mismo signo, durante
    `zona_semanas` semanas seguidas y en una comunidad con al menos `zona_min_locales` locales.
    """
    c = cfg.tipos.zona
    T = len(panel.fechas)
    ok = np.isfinite(panel.V) & np.isfinite(esp) & np.isfinite(aj.z_lento)
    V, E = np.where(ok, panel.V, 0.0), np.where(ok, esp, 0.0)
    n_sem = T // 7
    ini = T - n_sem * 7
    minimo, seguidas = np.log1p(float(c.min_pct)), int(c.semanas)
    filas = []
    for com, idx in panel.series.groupby("zona").indices.items():
        if com in ("N/D", None) or panel.series.restaurante_id.iloc[idx].nunique() < int(c.min_locales):
            continue
        v = V[ini:, idx].sum(axis=1).reshape(n_sem, 7).sum(axis=1)
        e = E[ini:, idx].sum(axis=1).reshape(n_sem, 7).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            dev = np.where(e > 0, np.log(v / e), np.nan)
        signo = np.where(np.abs(dev) >= minimo, np.sign(dev), 0)
        w = 0
        while w < n_sem:
            if signo[w] == 0:
                w += 1
                continue
            k = w
            while k + 1 < n_sem and signo[k + 1] == signo[w]:
                k += 1
            # la vuelta a lo normal tras un movimiento parece uno del signo contrario: no se avisa
            vuelta = bool(filas) and filas[-1]["comunidad"] == com and filas[-1]["direccion"] != (
                "caida" if signo[w] < 0 else "subida") and ini + 7 * w - filas[-1]["t_fin"] <= 7 * int(c.semanas_vuelta)
            if k - w + 1 >= seguidas and not vuelta:
                t0, t1 = ini + 7 * w, ini + 7 * (k + 1) - 1
                filas.append({
                    "tipo_alerta": "movimiento_zona", "ambito": "comunidad", "restaurante_id": None, "canal": None,
                    "comunidad": com, "provincia": None, "direccion": "caida" if signo[w] < 0 else "subida",
                    "t_ini": t0, "t_det": ini + 7 * (w + seguidas) - 1, "t_fin": t1,
                    "estado": "abierta" if k == n_sem - 1 else "cerrada",
                    "desviacion_pct": round(float(np.expm1(np.median(dev[w:k + 1]))) * 100, 1),
                    "impacto_eur": round(float((v[w:k + 1] - e[w:k + 1]).sum()), 2),
                    "locales": int(panel.series.restaurante_id.iloc[idx].nunique()),
                })
            w = k + 1
    return _formato(pd.DataFrame(filas), panel)


def marcar_en_zona(cam: pd.DataFrame, zon: pd.DataFrame) -> pd.DataFrame:
    """Un cambio de un local dentro de un movimiento de su comunidad, del mismo signo y a la vez, es parte de él."""
    cam = cam.copy()
    cam["en_zona"] = False
    for z in zon.itertuples(index=False):
        m = ((cam.comunidad == z.comunidad) & (cam.direccion == z.direccion)
             & (cam.fecha_inicio <= z.fecha_fin) & (cam.fecha_fin >= z.fecha_inicio))
        cam.loc[m, "en_zona"] = True
    return cam


# ------------------------------------------------------------------ días atípicos
def dias_atipicos(ep: pd.DataFrame) -> pd.DataFrame:
    """Los episodios de alertas diarias de `reto_web.episodios` en el formato común."""
    if ep is None or ep.empty:
        return pd.DataFrame(columns=COLUMNAS)
    out = pd.DataFrame({
        "tipo_alerta": "dia_atipico", "ambito": "local", "restaurante_id": ep.restaurante_id, "canal": ep.canal_reto,
        "comunidad": ep.zona, "provincia": ep.provincia,
        "direccion": np.where(ep.direccion == "caída", "caida", "subida"),
        "fecha_inicio": pd.to_datetime(ep.fecha_inicio).dt.strftime("%Y-%m-%d"),
        "fecha_aviso": pd.to_datetime(ep.fecha_deteccion).dt.strftime("%Y-%m-%d"),
        "fecha_fin": pd.to_datetime(ep.fecha_fin).dt.strftime("%Y-%m-%d"), "dias": ep.dias, "estado": ep.estado,
        "desviacion_pct": ep.desviacion_pct, "impacto_eur": ep.impacto_eur, "locales": 1, "en_zona": False,
    })
    return out[COLUMNAS]


def _formato(df: pd.DataFrame, panel: Panel) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=COLUMNAS)
    f = panel.fechas.strftime("%Y-%m-%d").to_numpy()
    df = df.assign(fecha_inicio=f[df.t_ini.to_numpy()], fecha_aviso=f[df.t_det.to_numpy()],
                   fecha_fin=f[df.t_fin.to_numpy()], dias=(df.t_fin - df.t_ini + 1).astype(int), en_zona=False)
    return df[COLUMNAS]


# ------------------------------------------------------------------ todo junto
def calcular(cfg: Cfg, panel: Panel | None = None, episodios_dia: pd.DataFrame | None = None) -> pd.DataFrame:
    """Los cuatro tipos en una tabla. Solo cuentan los que empiezan dentro del periodo evaluado."""
    panel, aj, cfg_d = ajuste(cfg, panel)
    corr, esp = sin_estacionalidad(aj, cfg.tipos)
    zon = zonas(panel, corr, esp, cfg)
    cam = marcar_en_zona(cambios(panel, corr, esp, cfg), zon)
    tabla = pd.concat([dias_atipicos(episodios_dia), cam, zon], ignore_index=True)
    ini = (cfg.get("explicados") or {}).get("periodo_inicio")
    if ini is not None and len(tabla):
        tabla = tabla[tabla.fecha_inicio >= str(ini)[:10]]
    return tabla.sort_values(["fecha_aviso", "tipo_alerta"]).reset_index(drop=True)


def resumen(tabla: pd.DataFrame, panel_fechas: pd.DatetimeIndex | None = None) -> dict:
    """Recuento por tipo, cuántos siguen abiertos y avisos por semana."""
    out = {}
    for t in TIPOS:
        x = tabla[tabla.tipo_alerta == t]
        if t != "movimiento_zona":
            x_ind = x[~x.en_zona.astype(bool)]
        else:
            x_ind = x
        semanas = max(1.0, (pd.to_datetime(x.fecha_aviso).max() - pd.to_datetime(x.fecha_aviso).min()).days / 7) if len(x) else 1.0
        out[t] = {"episodios": int(len(x)), "dentro_de_zona": int(x.en_zona.astype(bool).sum()),
                  "abiertos": int((x_ind.estado == "abierta").sum()), "por_semana": round(len(x_ind) / semanas, 1),
                  "mediana_dias": float(x.dias.median()) if len(x) else None}
    return out


# ------------------------------------------------------------------ banco de pruebas de los cambios
def _inyectar(V: np.ndarray, j: int, t0: int, forma: str, f: float, dias: int, rampa: int) -> np.ndarray:
    """Multiplica la serie j desde t0: escalón (factor f desde el primer día) o rampa (de 1 a f en `rampa` días)."""
    k = np.arange(dias)
    fac = np.full(dias, f) if forma == "escalon" else 1 + (f - 1) * np.minimum(1.0, (k + 1) / rampa)
    tramo = slice(t0, t0 + dias)
    V[tramo, j] = V[tramo, j] * fac
    return V


def banco(cfg: Cfg, semilla: int = 7, n: int = 240, n_zonas: int = 6) -> dict:
    """Escalones y rampas inyectados en series reales (y caídas de comunidades enteras) para medir los cambios.

    Por cada inyección: si se detecta (un episodio nuevo del mismo signo avisado mientras dura), con cuántos días
    de retraso y si el tipo es el correcto (escalón -> nivel, rampa -> tendencia). Los episodios que el detector ya
    daba sin inyectar no cuentan ni a favor ni en contra. Además, cuántos cambios da al año por serie en los datos
    sin tocar: es el ruido que vería negocio (sin etiquetas no se puede separar lo real de lo falso).
    """
    c = cfg.tipos.banco
    rng = np.random.default_rng(semilla)
    panel, aj, _ = ajuste(cfg)
    corr, esp = sin_estacionalidad(aj, cfg.tipos)
    d = _parametros(cfg)
    T, S = panel.V.shape
    dias, rampa = int(c.dias), int(c.rampa_dias)
    t_min, t_max = int(cfg.tipos.estacional_dias) + 84, T - dias - 1
    # series con datos completos en la ventana de inyección
    cand = [j for j in range(S) if np.isfinite(panel.V[t_min:, j]).mean() > 0.9]
    elegidas = rng.choice(cand, size=min(n, len(cand)), replace=False)
    claves = []
    V = panel.V.copy()
    for i, j in enumerate(elegidas):
        forma = "escalon" if i % 2 == 0 else "rampa"
        sube = rng.random() < 0.5
        lo, hi = c.subida if sube else c.caida
        f = float(rng.uniform(lo, hi))
        t0 = int(rng.integers(t_min, t_max))
        V = _inyectar(V, int(j), t0, forma, f, dias, rampa)
        claves.append({"j": int(j), "t0": t0, "forma": forma, "signo": 1 if sube else -1, "factor": round(f, 3)})
    base = episodios_cambio(corr, d, [k["j"] for k in claves])
    panel_i = replace(panel, V=V)
    diario = Cfg({**cfg, "baseline": {**cfg.baseline, "diario": True}})
    aj_i = baseline.ajustar_metrica(V, panel_i, diario, diario.get("simulacion", {}).get("fecha_corte_calendario"))
    corr_i, _ = sin_estacionalidad(aj_i, cfg.tipos)
    det = episodios_cambio(corr_i, d, [k["j"] for k in claves])
    filas = []
    for k in claves:
        b = base[base.j == k["j"]]
        x = det[(det.j == k["j"]) & (det.signo == k["signo"]) & (det.t_det >= k["t0"]) & (det.t_det < k["t0"] + dias)]
        # fuera lo que ya salía sin inyectar (mismo signo y solapado)
        x = x[[not ((b.signo == r.signo) & (b.t_ini <= r.t_fin) & (b.t_fin >= r.t_ini)).any() for r in x.itertuples()]]
        r = x.sort_values("t_det").iloc[0] if len(x) else None
        filas.append({**k, "detectado": r is not None, "retraso": int(r.t_det - k["t0"]) if r is not None else None,
                      "tipo": r.tipo if r is not None else None})
        # avisos en la serie que no son la inyección ni estaban antes
    res = pd.DataFrame(filas)
    out = {"semilla": semilla, "inyecciones": len(res), "dias_inyectados": dias, "rampa_dias": rampa}
    for forma, tipo_ok in (("escalon", "cambio_nivel"), ("rampa", "cambio_tendencia")):
        r = res[res.forma == forma]
        det_ = r[r.detectado]
        out[forma] = {"n": int(len(r)), "recall": round(float(r.detectado.mean()), 3),
                      "retraso_mediana_dias": float(det_.retraso.median()) if len(det_) else None,
                      "retraso_p90_dias": float(det_.retraso.quantile(0.9)) if len(det_) else None,
                      "tipo_correcto": round(float((det_.tipo == tipo_ok).mean()), 3) if len(det_) else None}
    # tamaño: recall por magnitud del cambio
    res["tam"] = pd.cut((res.factor - 1).abs(), [0, 0.2, 0.3, 1], labels=["<20 %", "20-30 %", ">30 %"])
    out["recall_por_tamano"] = {str(t): round(float(g.detectado.mean()), 3) for t, g in res.groupby("tam", observed=True)}
    # ruido: cambios por serie y año en los datos sin tocar
    todos = episodios_cambio(corr, d)
    anos = float(np.isfinite(corr.z_lento).sum()) / 365.0
    out["cambios_por_serie_y_ano"] = round(len(todos) / max(anos, 1e-9), 3)
    out["zona"] = _banco_zonas(cfg, panel, aj, rng, n_zonas)
    return out


def _banco_zonas(cfg: Cfg, panel: Panel, aj: baseline.Ajuste, rng, n: int) -> dict:
    """Caídas o subidas de toda una comunidad durante 5 semanas, en momentos distintos y sin solaparse."""
    c = cfg.tipos.banco
    T = len(panel.fechas)
    coms = [z for z, idx in panel.series.groupby("zona").indices.items()
            if panel.series.restaurante_id.iloc[idx].nunique() >= int(cfg.tipos.zona.min_locales)]
    elegidas = rng.choice(coms, size=min(n, len(coms)), replace=False)
    t_min = int(cfg.tipos.estacional_dias) + 84
    huecos = np.linspace(t_min, T - 36, len(elegidas) + 1).astype(int)
    V = panel.V.copy()
    claves = []
    for i, com in enumerate(elegidas):
        sube = i % 2 == 1
        f = float(rng.uniform(*(c.zona_subida if sube else c.zona_caida)))
        t0 = int(rng.integers(huecos[i], huecos[i + 1] - 35))
        for j in panel.series.index[panel.series.zona == com]:
            V[t0:t0 + 35, j] *= f
        claves.append({"comunidad": com, "t0": t0, "direccion": "subida" if sube else "caida", "factor": round(f, 3)})
    corr, esp = sin_estacionalidad(aj, cfg.tipos)
    base = zonas(panel, corr, esp, cfg)
    diario = Cfg({**cfg, "baseline": {**cfg.baseline, "diario": True}})
    panel_i = replace(panel, V=V)
    aj_i = baseline.ajustar_metrica(V, panel_i, diario, diario.get("simulacion", {}).get("fecha_corte_calendario"))
    corr_i, esp_i = sin_estacionalidad(aj_i, cfg.tipos)
    det = zonas(panel_i, corr_i, esp_i, cfg)
    f = panel.fechas.strftime("%Y-%m-%d").to_numpy()
    ok, retrasos = 0, []
    for k in claves:
        x = det[(det.comunidad == k["comunidad"]) & (det.direccion == k["direccion"])
                & (det.fecha_aviso >= f[k["t0"]]) & (det.fecha_aviso <= f[min(T - 1, k["t0"] + 41)])]
        x = x[~x.fecha_inicio.isin(base[base.comunidad == k["comunidad"]].fecha_inicio)]
        if len(x):
            ok += 1
            retrasos.append((pd.Timestamp(x.fecha_aviso.min()) - panel.fechas[k["t0"]]).days)
    return {"n": len(claves), "recall": round(ok / max(1, len(claves)), 3),
            "retraso_mediana_dias": float(np.median(retrasos)) if retrasos else None,
            "movimientos_en_datos_sin_tocar": int(len(base))}


# ------------------------------------------------------------------ línea de comandos
def argumentos(parser) -> None:
    parser.add_argument("--banco", action="store_true", help="mide los cambios con anomalías inyectadas")
    parser.add_argument("--semilla", type=int, default=7, help="semilla del banco")
    parser.add_argument("--salida", default="outputs", help="carpeta de salida")


def comando(cfg: Cfg, args) -> int:
    ruta = getattr(args, "config", None) or RAIZ / "config" / "rbe.yaml"
    cfg = cargar_config(ruta)
    salida = RAIZ / args.salida
    salida.mkdir(parents=True, exist_ok=True)
    if args.banco:
        r = banco(cfg, semilla=args.semilla)
        destino = salida / "rbe" / "banco_tipos.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False, indent=2))
        print(f"→ {destino}")
        return 0
    ep = None
    web = salida / "alertas_web.csv"
    if web.is_file():
        ep = pd.read_csv(web)
        ep = ep[ep.tipo_alerta == "puntual"] if "tipo_alerta" in ep else ep
    tabla = calcular(cfg, episodios_dia=ep)
    tabla.to_csv(salida / "tipos_alerta.csv", index=False, encoding="utf-8")
    print(json.dumps(resumen(tabla), ensure_ascii=False, indent=2))
    print(f"→ {salida / 'tipos_alerta.csv'}")
    return 0
