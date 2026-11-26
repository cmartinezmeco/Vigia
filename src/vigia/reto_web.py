"""Une el detector del reto (reto.py) con la aplicación web.

`vigia detectar` calcula una sola vez y guarda en outputs/:
  · anomalias.csv            la entrega del reto (una fila por restaurante · canal · día)
  · alertas_web.csv          las mismas alertas agrupadas en episodios (días seguidos), con título y explicación
  · vigia_datos.json         lo que pinta la interfaz
  · vigia_app.html           la aplicación autocontenida (doble clic)
`vigia servir` solo lee esos ficheros: no vuelve a entrenar.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import explain, geo, prioritize
from .config import Cfg, cargar_config
from .reto import Resultado

CANAL_WEB = {"sala": "Sala", "domicilio": "Domicilio", "autoking": "Autoking"}
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
COORD_EXTRA = {"ciudad-real": (38.99, -3.93), "la-coruna": (43.36, -8.41), "la-rioja": (42.47, -2.45),
               # Canarias se dibuja como recuadro al suroeste de la península (fuera del encuadre real)
               "las-palmas": (36.25, -9.25), "tenerife": (36.0, -9.9)}


NOMBRES = {"alava": "Álava", "almeria": "Almería", "avila": "Ávila", "caceres": "Cáceres", "cadiz": "Cádiz",
           "castellon": "Castellón", "cordoba": "Córdoba", "guipuzcoa": "Guipúzcoa", "jaen": "Jaén", "leon": "León",
           "malaga": "Málaga", "la-coruna": "A Coruña", "andalucia": "Andalucía", "aragon": "Aragón",
           "castilla-y-leon": "Castilla y León", "castilla-la-mancha": "Castilla-La Mancha", "cataluna": "Cataluña",
           "comunidad-de-madrid": "Comunidad de Madrid", "comunidad-valenciana": "Comunitat Valenciana",
           "pais-vasco": "País Vasco", "region-de-murcia": "Región de Murcia", "islas-baleares": "Illes Balears",
           "baleares": "Baleares", "tenerife": "Santa Cruz de Tenerife"}


def _nombre_prov(p) -> str:
    if not isinstance(p, str) or not p:
        return "Sin provincia"
    if p in NOMBRES:
        return NOMBRES[p]
    partes = p.split("-")
    return " ".join(w.capitalize() if i == 0 or w not in ("de", "la", "las", "y") else w for i, w in enumerate(partes))


def _coord(prov, orden: int):
    if isinstance(prov, str) and prov in COORD_EXTRA:
        la, lo = COORD_EXTRA[prov]
        r, ang = 0.27 * math.sqrt(orden), orden * 2.399963
        return round(la + r * math.sin(ang), 3), round(lo + r * math.cos(ang) / 0.76, 3)
    return geo.situar(prov if isinstance(prov, str) else "", "ES", orden) or (40.2, -3.6)


def ultimo_metrica(g: pd.DataFrame) -> str:
    """La métrica que manda en el último día del episodio: «tickets» o la de ventas (sola o con tickets)."""
    return "tickets" if str(g.metrica.iloc[-1]) == "tickets" else "ventas"


def episodios(res: Resultado, dia: pd.DataFrame, cfg: Cfg | None = None) -> pd.DataFrame:
    """Agrupa las alertas diarias en episodios (mismo restaurante, canal y sentido, días seguidos)."""
    D = res.D
    if dia.empty:
        return pd.DataFrame()
    s_idx = {sid: j for j, sid in enumerate(D.series.serie_id)}
    f_idx = {f.strftime("%Y-%m-%d"): t for t, f in enumerate(D.fechas)}
    d = prioritize.priorizar_diarias(dia, cfg)
    d["j"] = [s_idx[f"{r}|{c}"] for r, c in zip(d.restaurante_id, d.canal)]
    d["t"] = [f_idx[f] for f in d.fecha]
    d = d.sort_values(["j", "tipo", "t"])
    d["nuevo"] = (d.j != d.j.shift()) | (d.tipo != d.tipo.shift()) | (d.t - d.t.shift() > 1)
    d["ep"] = d.nuevo.cumsum()
    filas = []
    for _, g in d.groupby("ep"):
        j, t0, t1 = int(g.j.iloc[0]), int(g.t.min()), int(g.t.max())
        s = D.series.iloc[j]
        real, esp = float(g.ventas.sum()), float(g.ventas_esperadas.sum())
        tk, tke = float(g.tickets.sum()), float(g.tickets_esperados.sum())
        imp = real - esp
        tickets_pct = (tk / tke - 1) * 100 if tke > 0 else 0.0
        # La desviación del episodio es la de la métrica que manda, como en anomalias.csv y en la API (issue 104)
        desv = round(tickets_pct if ultimo_metrica(g) == "tickets" else ((real / esp - 1) * 100 if esp > 0 else 0.0), 1)
        if len(g) == 1 and g.metrica.iloc[0] in ("ventas", "tickets"):
            desv = float(g.desviacion_pct.iloc[0])          # un solo día: el mismo porcentaje que la entrega
        tm_pct = ((real / max(tk, 1)) / (esp / max(tke, 1e-9)) - 1) * 100 if esp > 0 and tke > 0 else 0.0
        palanca = "tickets" if abs(tickets_pct) >= 2 * abs(tm_pct) else ("ticket_medio" if abs(tm_pct) >= 2 * abs(tickets_pct) else "ambos")
        zmax = float(g.rareza.max())
        ultimo = g.iloc[-1]
        dias = int(t1 - t0 + 1)
        merc = float(np.expm1(np.nanmean(res.mercado_v[t0:t1 + 1, j])) * 100)
        # Contexto de las alertas diarias (reto.contexto_dia y explain.anotar_diarias), si viene calculado
        comp = g.comparables_pct.median() if "comparables_pct" in g else np.nan
        cal = sorted({x for v in g.get("calendario", pd.Series(dtype=str)).fillna("") for x in v.split(", ") if x})
        un_dia = {}
        if dias == 1 and "detalle" in g:
            un_dia = {"detalle": g.detalle.iloc[0], "explicacion_breve": g.explicacion.iloc[0],
                      "recomendacion_dia": g.recomendacion.iloc[0]}
        filas.append({
            "j": j, "t_ini": t0, "t_fin": t1, "restaurante_id": s.restaurante_id, "canal_reto": s.canal,
            "restaurante": f"{s.restaurante_id} · {_nombre_prov(s.provincia)}", "marca": "Burger King", "pais": "ES",
            "provincia": _nombre_prov(s.provincia), "zona": _nombre_prov(s.comunidad_autonoma), "tipologia": s.tipologia,
            "canal": CANAL_WEB[s.canal], "metrica": ultimo.metrica,
            "tipo_alerta": "puntual", "direccion": "caída" if g.tipo.iloc[0] == "caida" else "subida",
            "fecha_inicio": D.fechas[t0], "fecha_fin": D.fechas[t1], "fecha_deteccion": D.fechas[t1], "dias": dias,
            "dia_semana": DIAS[D.fechas[t0].dayofweek],
            # Abierta: sigue el último día, como «Qué mirar hoy» y «Abiertas hoy» de La red (issue 104)
            "estado": "abierta" if t1 >= D.T - 1 else "cerrada",
            "real_eur": round(real, 2), "esperado_eur": round(esp, 2),
            "desviacion_pct": desv, "impacto_eur": round(imp, 2), "desviacion_actual_pct": desv,
            "impacto_proyectado_4s_eur": None, "palanca": palanca, "tickets_pct": round(tickets_pct, 1),
            "ticket_medio_pct": round(tm_pct, 1), "comparables_pct": round(merc, 1),
            "comunidad_pct": round(float(comp), 1) if np.isfinite(comp) else None,
            "calendario": ", ".join(cal), "calendario_cerca": bool(cal),
            "confianza": "Alta" if zmax >= 10 else "Media" if zmax >= 6.5 else "Baja",
            "confianza_motivo": f"se aleja {zmax:.1f} veces de su variabilidad habitual",
            "severidad": round(zmax, 2), "persistencia": dias, "rareza": round(zmax, 2),
            "impacto_diario_eur": round(ultimo.impacto_eur, 2),
            "comp_impacto": ultimo.comp_impacto, "comp_rareza": ultimo.comp_rareza, "comp_urgencia": ultimo.comp_urgencia,
            "urgencia": ultimo.urgencia, "racha_dias": int(ultimo.racha_dias), "canales_dia": int(ultimo.canales_dia),
            "repeticiones_recientes": int(ultimo.repeticiones_recientes),
            "score": ultimo.prioridad_puntos, "prioridad": ultimo.prioridad, "agrupada_en": "", "n_restaurantes": 1,
            **un_dia,
        })
    ep = pd.DataFrame(filas)
    ep = ep.sort_values("score", ascending=False).reset_index(drop=True)
    ep.insert(0, "alerta_id", [f"A{i + 1:05d}" for i in range(len(ep))])
    # Otros canales del mismo restaurante con alerta solapada, y alertas previas de la serie en 12 meses
    afect, previas = [], []
    for a in ep.itertuples():
        otros = ep[(ep.restaurante_id == a.restaurante_id) & (ep.canal != a.canal)
                   & (ep.t_ini <= a.t_fin) & (ep.t_fin >= a.t_ini)]
        afect.append(", ".join(f"{o.canal} ({o.desviacion_pct:+.0f} %)".replace("-", "−") for o in otros.itertuples()))
        previas.append(int(((ep.j == a.j) & (ep.t_fin < a.t_ini) & (ep.t_fin >= a.t_ini - 365)).sum()))
    ep["canales_afectados"] = afect
    ep["alertas_previas_12m"] = previas
    ep = explain.anotar(ep)
    # Episodios de un día: el detalle ampliado y la recomendación de la alerta diaria (mismas cifras que el CSV)
    if "detalle" in ep:
        uno = ep.detalle.notna() & (ep.detalle != "")
        ep.loc[uno, "explicacion"] = ep.loc[uno, "detalle"]
        ep.loc[uno, "recomendacion"] = ep.loc[uno, "recomendacion_dia"]
        ep = ep.drop(columns=["detalle", "recomendacion_dia"])
    return ep


def red_dia(res: Resultado, ep: pd.DataFrame, dias: int = 90) -> dict:
    """Lo mismo que /api/red para el último día, para la vista Hoy del HTML que se abre sin servidor."""
    from .api import RED_LOCAL_DIAS, resumen_red

    D = res.D
    T = D.T
    t0 = max(0, T - max(dias, RED_LOCAL_DIAS))
    fechas = D.fechas[t0:].strftime("%Y-%m-%d")
    n, S = T - t0, D.S
    series = pd.DataFrame({
        "fecha": np.repeat(fechas.to_numpy(), S), "restaurante_id": np.tile(D.series.restaurante_id.to_numpy(), n),
        "ventas": D.V[t0:].ravel(), "ventas_esperadas": res.esperado_v[t0:].ravel(),
        "evaluable": (~res.explicado[t0:]).ravel()})
    series = series[series.ventas.notna()]
    filas = [] if ep.empty else [(D.fechas[t].strftime("%Y-%m-%d"), e.restaurante_id,
                                  "caida" if e.direccion == "caída" else "subida")
                                 for e in ep.itertuples() for t in range(max(int(e.t_ini), t0), int(e.t_fin) + 1)]
    alertas = pd.DataFrame(filas, columns=["fecha", "restaurante_id", "tipo"])
    fin = D.fechas[-1].strftime("%Y-%m-%d")
    ini = D.fechas[max(0, T - dias)].strftime("%Y-%m-%d")
    return {"dia_simulado": fin, **resumen_red(series, alertas, ini, fin)}


def _ints(x) -> list:
    return [None if not np.isfinite(v) else int(round(float(v))) for v in x]


def datos_front(res: Resultado, ep: pd.DataFrame, importancia: pd.DataFrame | None = None, mapa: dict | None = None,
                n_top: int = 40, dias: int = 182, metricas: dict | None = None) -> dict:
    """Mismo formato que web.datos_front, construido desde el detector del reto."""
    D = res.D
    T = D.T
    HOY, L = T - 1, min(dias, T)
    I0 = HOY - L + 1
    n_sem = max(4, min(26, L // 7))
    M = mapa

    def P(lat, lon):
        return ((lon - M["lon0"]) * M["c"] * M["k"], (M["lat1"] - lat) * M["k"])

    x0, y0 = P(44.2, -10.4)
    x1, y1 = P(35.4, 4.6)
    vb = [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]

    V, E = D.V, res.esperado_v
    rest_ids = D.series.restaurante_id.values

    # Totales por restaurante (suma de canales) para la red y la matriz semanal
    rids = sorted(set(rest_ids))
    VT = np.zeros((T, len(rids)))
    ET = np.zeros((T, len(rids)))
    for k, r in enumerate(rids):
        cols = rest_ids == r
        VT[:, k] = np.nansum(V[:, cols], axis=1)
        ET[:, k] = np.nansum(np.where(np.isnan(V[:, cols]), 0, E[:, cols]), axis=1)
    sem, sem_a, sem_r = [], [], []
    for w in range(n_sem - 1, -1, -1):
        b = HOY - 7 * w
        a0 = b - 6
        real, esp = VT[a0:b + 1].sum(), ET[a0:b + 1].sum()
        sem.append(round((real / esp - 1) * 100, 2) if esp else 0.0)
        sem_a.append(int(a0))
        sem_r.append(round(float(real)))
    matriz = {}
    for k, r in enumerate(rids):
        v = []
        for w in range(n_sem - 1, -1, -1):
            b = HOY - 7 * w
            re_, es_ = VT[b - 6:b + 1, k].sum(), ET[b - 6:b + 1, k].sum()
            v.append(round((re_ / es_ - 1) * 100, 1) if es_ > 0 and re_ > 0 else None)
        matriz[r] = v

    def media4(v):
        xs = [x for x in (v or [])[-4:] if x is not None]
        return round(sum(xs) / len(xs), 1) if xs else None

    principales = ep.sort_values(["estado", "score"], ascending=[True, False]) if not ep.empty else ep
    top = principales.head(n_top)
    abiertas = ep[ep.estado == "abierta"].groupby("restaurante_id").size().to_dict() if not ep.empty else {}
    maestro = D.restaurantes.set_index("restaurante_id")
    rest, mat, orden_prov = [], [], {}
    for k, r in enumerate(rids):
        s = maestro.loc[r] if r in maestro.index else None
        prov = s.provincia if s is not None else None
        n = orden_prov.get(prov, 0)
        orden_prov[prov] = n + 1
        lat, lon = _coord(prov, n)
        x, y = P(lat, lon)
        vol = float(np.nanmedian(VT[-90:, k][VT[-90:, k] > 0])) if (VT[-90:, k] > 0).any() else 0.0
        m4 = media4(matriz[r])
        item = {"id": r, "n": f"{r} · {_nombre_prov(prov)}", "m": "BK", "pais": "ES", "prov": _nombre_prov(prov),
                "zona": _nombre_prov(s.comunidad_autonoma if s is not None else None),
                "tip": s.tipologia if s is not None and isinstance(s.tipologia, str) else "",
                "tam": s.tamano if s is not None and isinstance(s.tamano, str) else None,
                "ubi": s.ubicacion if s is not None and isinstance(s.ubicacion, str) else None,
                "x": round((x - vb[0]) / vb[2] * 100, 2), "y": round((y - vb[1]) / vb[3] * 100, 2),
                "vol": round(vol), "m4": m4, "ab": int(abiertas.get(r, 0))}
        rest.append(item)
        mat.append({"id": r, "n": item["n"], "m": "BK", "pais": "ES", "v": matriz[r], "m4": m4, "ab": item["ab"]})

    campos = [c for c in ep.columns if c not in ("j", "t_ini", "t_fin", "canal_reto")] if not ep.empty else []
    top_items, win = [], {}
    for a in top.to_dict("records"):
        it = {c: _limpio(a.get(c)) for c in campos}
        it["t0"], it["t1"], it["td"] = int(a["t_ini"]), int(a["t_fin"]), int(a["t_fin"])
        it["k"] = f"{a['restaurante_id']}|{a['canal_reto']}"
        top_items.append(it)
        j = int(a["j"])
        i0 = max(0, a["t_ini"] - 75)
        i1 = min(HOY, max(a["t_fin"] + 35, a["t_ini"] + 120))
        r_, e_ = _ints(V[i0:i1 + 1, j]), _ints(E[i0:i1 + 1, j])
        pre = [x - y for x, y in zip(r_[:75], e_[:75]) if x is not None and y is not None]
        sd = math.sqrt(sum((p - sum(pre) / len(pre)) ** 2 for p in pre) / len(pre)) if len(pre) >= 6 else 0.0
        win[a["alerta_id"]] = {"i0": int(i0), "r": r_, "e": e_, "sd": round(sd)}

    todas = [[a.alerta_id, a.restaurante_id, int(a.t_ini), int(a.t_fin), int(a.t_fin), round(a.score), a.prioridad[0],
              1 if a.direccion == "subida" else -1, round(a.impacto_eur), a.tipo_alerta, a.canal]
             for a in principales.itertuples()] if not ep.empty else []

    # Festivos nacionales del periodo mostrado (para anotar los gráficos)
    nac = D.cal["festivo_nacional"].max(axis=1)
    fest = [[int(t - I0), "Festivo nacional"] for t in np.where(nac[I0:] > 0)[0] + I0]

    imp = []
    if importancia is not None and not importancia.empty:
        iv = importancia[importancia.modelo == importancia.modelo.iloc[0]].head(10)
        imp = [[r.nombre, round(float(r.importancia) * 100, 1)] for r in iv.itertuples()]
    g = metricas or {}
    p = (D.cfg if D.cfg is not None else cargar_config()).priorizacion
    return {"hoy": int(HOY), "i0": int(I0), "L": int(L), "f0": D.fechas[0].strftime("%Y-%m-%d"),
            "hasta": D.fechas[-1].strftime("%Y-%m-%d"), "generado": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
            "sinteticos": False, "rest": rest,
            "prioridad_diaria": {"pesos": {"wi": 100 * p.peso_impacto, "ws": 100 * p.peso_severidad,
                                          "wp": 100 * p.peso_persistencia},
                                 "alta": p.umbral_alta, "media": p.umbral_media, "ventana": p.urgencia_ventana_dias},
            "mapa": {"vb": vb, "propios": " ".join(p["d"] for p in M["paises"] if p["iso"] in ("ES",)),
                     "otros": " ".join(p["d"] for p in M["paises"] if p["iso"] not in ("ES",))},
            "top": top_items, "series": {}, "mat": mat, "sem": sem, "semA": sem_a, "semR": sem_r, "todas": todas,
            "fest": fest, "camp": [], "win": win, "importancia": imp, "red": red_dia(res, ep),
            "met": {"f1": g.get("f1"), "p": g.get("precision"), "r": g.get("recall")}}


def _limpio(v):
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


@dataclass
class ResultadoWeb:
    """Lo que necesitan la web y el servidor (sin volver a calcular nada)."""
    cfg: Cfg
    alertas: pd.DataFrame
    front: dict


def guardar(salida: Path, ep: pd.DataFrame, front: dict) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    ep.drop(columns=[c for c in ("j", "t_ini", "t_fin") if c in ep.columns]).to_csv(
        salida / "alertas_web.csv", index=False, encoding="utf-8")
    (salida / "vigia_datos.json").write_text(json.dumps(front, ensure_ascii=False, separators=(",", ":")),
                                             encoding="utf-8")


def cargar(salida: Path, cfg: Cfg) -> ResultadoWeb | None:
    j, c = salida / "vigia_datos.json", salida / "alertas_web.csv"
    if not (j.exists() and c.exists()):
        return None
    al = pd.read_csv(c, keep_default_na=False, na_values=[""])
    for col in ("fecha_inicio", "fecha_fin", "fecha_deteccion"):
        al[col] = pd.to_datetime(al[col])
    al["agrupada_en"] = al["agrupada_en"].fillna("")
    return ResultadoWeb(cfg=cfg, alertas=al, front=json.loads(j.read_text(encoding="utf-8")))
