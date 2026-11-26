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
        # El acumulador se salta los días sin datos: si la serie deja de tener datos (cierre, baja del canal), el
        # cambio se cerraría nunca. Se cierra en el último día con datos y solo sigue abierto si hay datos recientes
        con_datos = np.where(np.isfinite(aj.z_lento[:, j]))[0]
        ultimo = int(con_datos[-1]) if len(con_datos) else -1
        T = aj.y.shape[0]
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
            t_fin = min(int(ep["t_fin"]), ultimo)
            abierta = ep["motivo_cierre"] == "abierta" and ultimo >= T - 1 - int(d.dias_sin_datos)
            filas.append({"j": j, "tipo": tipo, "signo": int(ep["signo"]), "t_ini": int(ep["t_ini"]),
                          "t_det": int(ep["t_det"]), "t_fin": max(t_fin, int(ep["t_det"])), "abierta": abierta})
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
def _semanas_zona(panel: Panel, ok: np.ndarray, esp: np.ndarray, idx: np.ndarray, ini: int, n_sem: int):
    """Por semanas: la desviación típica de los locales de la zona (mediana de cada restaurante · canal, en log) y
    las ventas y lo esperado sumados. La mediana hace falta para que un solo local que cae mucho no mueva su zona."""
    V = np.where(ok[ini:, idx], panel.V[ini:, idx], 0.0).reshape(n_sem, 7, len(idx))
    E = np.where(ok[ini:, idx], esp[ini:, idx], 0.0).reshape(n_sem, 7, len(idx))
    n = ok[ini:, idx].reshape(n_sem, 7, len(idx)).sum(axis=1)
    vs, es = V.sum(axis=1), E.sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        dev_s = np.where((n >= 4) & (es > 0) & (vs > 0), np.log(vs / es), np.nan)
    validos = np.isfinite(dev_s).sum(axis=1)
    dev = np.full(n_sem, np.nan)
    hay = validos >= 3
    dev[hay] = np.nanmedian(dev_s[hay], axis=1)
    return dev, vs.sum(axis=1), es.sum(axis=1)


def zonas(panel: Panel, aj: baseline.Ajuste, esp: np.ndarray, cfg: Cfg) -> pd.DataFrame:
    """Comunidades enteras desviadas varias semanas seguidas.

    Por semanas (bloques de 7 días que terminan el último día con datos), la desviación de cada restaurante · canal
    de la comunidad en los días comparables, log(ventas / esperado), y la de la comunidad es la mediana de todas:
    tiene que moverse la mayoría de sus locales, no basta con que uno caiga mucho. Los euros son la suma.
    Lo esperado ya lleva el movimiento de toda la red y la estacionalidad propia de cada local, así que lo que queda
    es lo específico de la comunidad. Hay movimiento si la desviación supera el mínimo, con el mismo signo, durante
    `zona_semanas` semanas seguidas y en una comunidad con al menos `zona_min_locales` locales.
    """
    c = cfg.tipos.zona
    T = len(panel.fechas)
    ok = np.isfinite(panel.V) & np.isfinite(esp) & np.isfinite(aj.z_lento)
    n_sem = T // 7
    ini = T - n_sem * 7
    minimo, seguidas = np.log1p(float(c.min_pct)), int(c.semanas)
    filas = []
    for com, idx in panel.series.groupby("zona").indices.items():
        if com in ("N/D", None) or panel.series.restaurante_id.iloc[idx].nunique() < int(c.min_locales):
            continue
        dev, v, e = _semanas_zona(panel, ok, esp, idx, ini, n_sem)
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
def calcular(cfg: Cfg, panel: Panel | None = None, episodios_dia: pd.DataFrame | None = None,
             con_app: bool = False):
    """Los cuatro tipos en una tabla. Solo cuentan los que empiezan dentro del periodo evaluado.
    Con `con_app`, devuelve además lo que pinta la app de los cambios y zonas activos (`para_app`)."""
    panel, aj, cfg_d = ajuste(cfg, panel)
    corr, esp = sin_estacionalidad(aj, cfg.tipos)
    zon = zonas(panel, corr, esp, cfg)
    cam = marcar_en_zona(cambios(panel, corr, esp, cfg), zon)
    tabla = pd.concat([dias_atipicos(episodios_dia), cam, zon], ignore_index=True)
    ini = (cfg.get("explicados") or {}).get("periodo_inicio")
    if ini is not None and len(tabla):
        tabla = tabla[tabla.fecha_inicio >= str(ini)[:10]]
    tabla = tabla.sort_values(["fecha_aviso", "tipo_alerta"]).reset_index(drop=True)
    return (tabla, para_app(tabla, panel, corr, esp, cfg)) if con_app else tabla


# ------------------------------------------------------------------ lo que pinta la app
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
CANAL_TXT = {"sala": "Sala", "domicilio": "Domicilio", "autoking": "Autoking"}
CANAL_ART = {"sala": "la sala", "domicilio": "el domicilio", "autoking": "el autoking"}
REVISAR = {
    ("cambio_nivel", "caida"): "Qué cambió ese día y sigue así: obras o cierres cerca, horario, plantilla, carta o "
                               "precios, o un competidor nuevo en la zona.",
    ("cambio_nivel", "subida"): "Qué cambió ese día y si se puede mantener o llevar a otros locales: una acción "
                                "comercial, una apertura cerca o un cambio en la zona. Que stock y plantilla aguanten.",
    ("cambio_tendencia", "caida"): "Algo que va a más semana a semana: tiempos de servicio, valoraciones, "
                                   "competencia nueva o cambios en el entorno del local.",
    ("cambio_tendencia", "subida"): "Qué está funcionando y si se puede llevar a locales parecidos; que stock y "
                                    "plantilla acompañen el crecimiento.",
    ("movimiento_zona", "caida"): "Algo común a toda la comunidad: tiempo, eventos, obras, campañas locales o la "
                                  "competencia en la zona. Conviene mirarlo con la dirección de zona, no local a local.",
    ("movimiento_zona", "subida"): "Algo común a toda la comunidad: turismo, eventos o campañas locales. Conviene "
                                   "aprovecharlo con stock y plantilla en toda la zona.",
}


def _num(v):
    """None en vez de NaN: el JSON de la app no admite NaN."""
    return None if v is None or not np.isfinite(float(v)) else round(float(v), 1)


def _fecha_txt(f: str) -> str:
    d = pd.Timestamp(f)
    return f"{d.day} de {MESES[d.month - 1]}"


def _textos(a, nombre: str, semanas: int | None = None) -> tuple[str, str]:
    """Título y explicación de un cambio o una zona, en lenguaje de negocio."""
    cae = a.direccion == "caida"
    x = abs(_num(a.desviacion_pct) or 0)
    desde = _fecha_txt(a.fecha_inicio)
    pct = f"{x:.0f} %"
    eur = f"{abs(a.impacto_eur):,.0f} €".replace(",", ".")
    sigue = "y sigue así" if a.estado == "abierta" else f"hasta el {_fecha_txt(a.fecha_fin)}"
    if a.tipo_alerta == "movimiento_zona":
        titulo = f"{nombre}: toda la comunidad vende un {pct} {'menos' if cae else 'más'} desde el {desde}"
        texto = (f"Los {a.locales} locales de {nombre} llevan {semanas} semanas seguidas por "
                 f"{'debajo' if cae else 'encima'} de lo habitual, un {pct} en conjunto ({'−' if cae else '+'}{eur}). "
                 "No es de un local concreto: es de toda la zona. Los cambios de sus locales en el mismo sentido "
                 "forman parte de este movimiento.")
        return titulo, texto
    canal, el_canal = CANAL_TXT.get(a.canal, a.canal), CANAL_ART.get(a.canal, a.canal)
    if a.tipo_alerta == "cambio_nivel":
        titulo = f"{canal} de {nombre}: vende un {pct} {'menos' if cae else 'más'} desde el {desde}"
        texto = (f"Desde el {desde} {el_canal} vende a otro nivel, un {pct} por "
                 f"{'debajo' if cae else 'encima'} de lo habitual, {sigue}. Lleva {a.dias} días y suma "
                 f"{'−' if cae else '+'}{eur} frente a lo habitual.")
    else:
        titulo = f"{canal} de {nombre}: {'cae' if cae else 'sube'} poco a poco desde el {desde}"
        texto = (f"Desde el {desde} {el_canal} se va {'alejando por debajo' if cae else 'alejando por encima'} "
                 f"de lo habitual semana a semana, {sigue}: ya está un {pct} {'por debajo' if cae else 'por encima'}. "
                 f"Lleva {a.dias} días y suma {'−' if cae else '+'}{eur}.")
    texto += " Lo habitual ya descuenta cómo se movía este local estas mismas semanas del año pasado."
    if a.en_zona:
        texto += " Su comunidad entera se mueve igual: es parte de un movimiento de zona."
    return titulo, texto


def para_app(tabla: pd.DataFrame, panel: Panel, aj: baseline.Ajuste, esp: np.ndarray, cfg: Cfg) -> list[dict]:
    """Cambios y zonas abiertos, o cerrados en los últimos `app_dias_recientes` días, con su serie.

    Local: ventas diarias y lo habitual (ya sin la estacionalidad propia) desde unas semanas antes de empezar.
    Zona: la desviación de la comunidad semana a semana. Las cifras son las de `tipos_alerta.csv`.
    """
    from .reto_web import _nombre_prov
    c = cfg.tipos
    T = len(panel.fechas)
    f = panel.fechas.strftime("%Y-%m-%d")
    fi = {x: t for t, x in enumerate(f)}
    reciente = f[max(0, T - int(c.app_dias_recientes))]
    sel = tabla[tabla.tipo_alerta.isin(["cambio_nivel", "cambio_tendencia", "movimiento_zona"])
                & ((tabla.estado == "abierta") | (tabla.fecha_fin >= reciente))]
    col = {sid: j for j, sid in enumerate(panel.series.restaurante_id + "|" + panel.series.canal)}
    ok = np.isfinite(panel.V) & np.isfinite(esp) & np.isfinite(aj.z_lento)
    # cuándo lo habría visto una revisión semanal con el mismo número de avisos que Vigía (ventaja.py)
    from . import ventaja
    fin_s, dev_s = ventaja.semanas(panel.V, np.where(np.isfinite(aj.z_lento), esp, np.nan), panel.fechas)
    av_s = ventaja.avisos_semanales(dev_s, float(c.ventaja.app_umbral_pct), int(c.ventaja.app_semanas))
    out = []
    for k, a in enumerate(sel.itertuples(index=False)):
        t0, td, t1 = fi[a.fecha_inicio], fi[a.fecha_aviso], fi[a.fecha_fin]
        it = {"id": f"C{k + 1:04d}", "tipo": a.tipo_alerta, "ambito": a.ambito, "rid": a.restaurante_id,
              "canal": a.canal, "com": a.comunidad, "prov": a.provincia, "sube": a.direccion == "subida",
              "t0": t0, "td": td, "t1": t1, "dias": int(a.dias), "abierta": a.estado == "abierta",
              "pct": _num(a.desviacion_pct), "eur": round(float(a.impacto_eur)), "locales": int(a.locales),
              "en_zona": bool(a.en_zona), "revisar": REVISAR[(a.tipo_alerta, a.direccion)]}
        if a.ambito == "local":
            j = col[f"{a.restaurante_id}|{a.canal}"]
            i0 = max(0, min(t0 - 42, T - int(c.app_ventana_dias)))
            it["i0"] = int(i0)
            it["r"] = [None if not np.isfinite(v) else round(float(v)) for v in panel.V[i0:, j]]
            it["e"] = [None if not np.isfinite(v) else round(float(v)) for v in esp[i0:, j]]
            ts = ventaja.primer_aviso(av_s, fin_s, j, 1 if a.direccion == "subida" else -1, t0, min(T - 1, t1 + 28))
            it["semanal"] = {"umbral": round(float(c.ventaja.app_umbral_pct) * 100, 1), "semanas": int(c.ventaja.app_semanas),
                         "t": ts, "dias": None if ts is None else int(ts - td), "eur": None}
            if ts is not None and ts != td:
                a0, a1 = sorted((td, ts))
                v, e = panel.V[a0 + 1:a1 + 1, j], esp[a0 + 1:a1 + 1, j]
                m = np.isfinite(v) & np.isfinite(e)
                it["semanal"]["eur"] = round(abs(float((v[m] - e[m]).sum())))
            prov = a.provincia if isinstance(a.provincia, str) and a.provincia not in ("N/D", "-") else None
            it["titulo"], it["texto"] = _textos(a, f"{a.restaurante_id} · {_nombre_prov(prov)}" if prov else a.restaurante_id)
        else:
            idx = np.where(panel.series.zona.to_numpy() == a.comunidad)[0]
            n_sem = T // 7
            ini = T - n_sem * 7
            dev, _, _ = _semanas_zona(panel, ok, esp, idx, ini, n_sem)
            w0 = max(0, n_sem - int(c.app_semanas_zona))
            dev = np.expm1(dev[w0:]) * 100
            it["semA"] = [int(ini + 7 * w) for w in range(w0, n_sem)]
            it["sem"] = [None if not np.isfinite(v) else round(float(v), 1) for v in dev]
            semanas = max(1, round(int(a.dias) / 7))
            it["titulo"], it["texto"] = _textos(a, _nombre_prov(a.comunidad), semanas)
        out.append(it)
    # Lo que más pesa primero: abiertas, fuera de zona y por euros
    out.sort(key=lambda x: (not x["abierta"], x["en_zona"], -abs(x["eur"])))
    return out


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


def inyectar_cambios(cfg: Cfg, panel: Panel, rng, n: int) -> tuple[np.ndarray, list[dict]]:
    """Las ventas con `n` escalones y rampas metidos en series reales al azar, y la clave de cada uno."""
    c = cfg.tipos.banco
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
    return V, claves


def ajuste_inyectado(cfg: Cfg, panel: Panel, V: np.ndarray) -> tuple[baseline.Ajuste, np.ndarray]:
    """El patrón esperado recalculado con las ventas inyectadas, sin la estacionalidad propia."""
    diario = Cfg({**cfg, "baseline": {**cfg.baseline, "diario": True}})
    aj_i = baseline.ajustar_metrica(V, replace(panel, V=V), diario, diario.get("simulacion", {}).get("fecha_corte_calendario"))
    return sin_estacionalidad(aj_i, cfg.tipos)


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
    dias, rampa = int(c.dias), int(c.rampa_dias)
    V, claves = inyectar_cambios(cfg, panel, rng, n)
    base = episodios_cambio(corr, d, [k["j"] for k in claves])
    corr_i, _ = ajuste_inyectado(cfg, panel, V)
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
    parser.add_argument("--ventaja", action="store_true",
                        help="cuántos días antes avisa Vigía que una revisión semanal (necesita vigia detectar)")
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
    if args.ventaja:
        from . import ventaja
        ruta_t = salida / "tipos_alerta.csv"
        if not ruta_t.is_file():
            print(f"Falta {ruta_t}: ejecuta antes vigia detectar.")
            return 1
        r = ventaja.medir(cfg, pd.read_csv(ruta_t), semilla=args.semilla)
        destino = salida / "rbe" / "ventaja.json"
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
