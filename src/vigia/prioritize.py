"""Medición de cada episodio (impacto en €, palanca, contexto) y ranking de prioridad.

prioridad = 100 × impacto^a × severidad^b × persistencia^c × ajustes
  · impacto      -> euros desviados frente a lo esperado (o proyectados a 4 semanas si sigue abierta)
  · severidad    -> cuánto se sale de la variabilidad normal de ESE restaurante·canal
  · persistencia -> cuántos días dura
Media geométrica ponderada: una alerta necesita algo de las tres cosas para subir arriba.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .baseline import Ajuste
from .config import Cfg, cargar_config
from .io import FLAGS, TOTAL, Panel

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
PAISES = {"ES": "España", "PT": "Portugal", "IT": "Italia"}
VENTANA_REF = 34          # días tras el inicio en los que la referencia lenta sigue "limpia"


def priorizar_diarias(alertas: pd.DataFrame, cfg: Cfg | None = None) -> pd.DataFrame:
    """Añade el orden de negocio a las alertas diarias conservando el score de detección."""
    p = (cfg if cfg is not None else cargar_config()).priorizacion
    d = alertas.sort_values(["restaurante_id", "canal", "tipo", "fecha"], kind="stable").copy()
    serie = ["restaurante_id", "canal", "tipo"]
    d["dia"] = pd.to_datetime(d.fecha)
    inicio = d.groupby(serie, sort=False).dia.diff().dt.days.ne(1)
    d["racha_id"] = inicio.cumsum()
    d["racha_dias"] = d.groupby("racha_id", sort=False).cumcount() + 1
    d["canales_dia"] = d.groupby(["restaurante_id", "fecha"], sort=False).canal.transform("nunique")
    d["repeticiones_recientes"] = 0
    ventana = np.timedelta64(int(p.urgencia_ventana_dias), "D")
    for _, grupo in d.groupby(serie, sort=False):
        fechas = grupo.dia.to_numpy(dtype="datetime64[D]")
        comienzos = fechas[inicio.loc[grupo.index].to_numpy()]
        comienzo_actual = comienzos[np.searchsorted(comienzos, fechas, side="right") - 1]
        d.loc[grupo.index, "repeticiones_recientes"] = (
            np.searchsorted(comienzos, comienzo_actual)
            - np.searchsorted(comienzos, np.minimum(fechas - ventana, comienzo_actual))
        )
    d["impacto_eur"] = d.ventas - d.ventas_esperadas
    abs_eur = d.impacto_eur.abs()
    d["comp_impacto"] = abs_eur / (abs_eur + float(p.impacto_ref_eur))
    d["rareza"] = d[["z_ventas", "z_tickets"]].abs().max(axis=1).fillna(0)
    d["comp_rareza"] = (d.rareza / float(p.rareza_ref_diaria)).clip(upper=1)
    d["comp_urgencia"] = (
        (d.racha_dias / float(p.urgencia_racha_ref)).clip(upper=1)
        + ((d.canales_dia - 1) / max(1, int(p.urgencia_canales_ref) - 1)).clip(upper=1)
        + (d.repeticiones_recientes / float(p.urgencia_repeticiones_ref)).clip(upper=1)
    ) / 3
    componentes = d[["comp_impacto", "comp_rareza", "comp_urgencia"]]
    pesos = np.array([p.peso_impacto, p.peso_severidad, p.peso_persistencia])
    d["prioridad_puntos"] = (100 * (componentes @ pesos) / (pesos.sum() or 1)).round(1)
    for columna, puntos in (("prioridad", d.prioridad_puntos), ("urgencia", 100 * d.comp_urgencia)):
        d[columna] = np.select([puntos >= p.umbral_alta, puntos >= p.umbral_media], ["Alta", "Media"], default="Baja")
    return d.drop(columns=["dia", "racha_id"]).reindex(alertas.index)


def _pct(x: float) -> float:
    return float(np.expm1(x))


def medir(panel: Panel, aj_v: Ajuste, aj_k: Ajuste, ep: pd.DataFrame, if_pct: np.ndarray | None, cfg: Cfg) -> pd.DataFrame:
    if ep.empty:
        return pd.DataFrame()
    p, d = cfg.priorizacion, cfg.deteccion
    fechas, series, T = panel.fechas, panel.series, panel.T
    canal = series.canal.values
    filas = []
    for r in ep.itertuples(index=False):
        j, t0, t1 = int(r.j), int(r.t_ini), int(r.t_fin)
        s = series.iloc[j]
        sl = slice(t0, t1 + 1)
        y = aj_v.y[sl, j]
        cambio = r.tipo in ("cambio_nivel", "cambio_tendencia", "recuperacion")
        pct_actual = proy = np.nan
        if r.tipo == "mercado":
            cols = np.where(aj_v.grupo == r.grupo)[0]
            yy = aj_v.y[sl][:, cols]
            esp = yy / np.exp(aj_v.m_bruto[sl][:, cols])
            real, esperado = float(np.nansum(yy)), float(np.nansum(esp))
            e_v = float(np.nanmean(aj_v.m_bruto[sl, j]))
            e_k = float(np.nanmean(aj_k.m_bruto[sl, j]))
            s_typ = 0.03
            n_rest = len(cols)
        elif cambio:
            e_seg = aj_v.e_lento[sl, j]
            limpio = np.arange(len(y)) <= VENTANA_REF
            cola = e_seg[limpio][-7:]
            pct_actual = _pct(np.nanmedian(cola)) if np.isfinite(cola).any() else 0.0
            esp = np.where(limpio, aj_v.esp_lento[sl, j], y / (1 + pct_actual))
            ok = ~np.isnan(y) & ~np.isnan(esp)
            real, esperado = float(y[ok].sum()), float(esp[ok].sum())
            e_v = float(np.nanmean(e_seg[limpio]))
            e_k = float(np.nanmean(aj_k.e_lento[sl, j][limpio]))
            s_typ = float(np.nanmedian(aj_v.s_lento[sl, j])) / 2.0      # la mediana semanal es más estable que un día
            if r.abierta:
                proy = float(np.nanmean(y[-7:]) * pct_actual / (1 + pct_actual) * 28)
            n_rest = 1
        else:
            esp = aj_v.esp_rapido[sl, j]
            ok = ~np.isnan(y) & ~np.isnan(esp)
            real, esperado = float(y[ok].sum()), float(esp[ok].sum())
            e_v = float(np.nanmean(aj_v.e_rapido[sl, j]))
            e_k = float(np.nanmean(aj_k.e_rapido[sl, j]))
            s_typ = float(np.nanmedian(aj_v.s_rapido[sl, j])) * 1.5
            n_rest = 1
        impacto = real - esperado
        desv = impacto / esperado if esperado > 0 else 0.0
        if not np.isfinite(e_k):
            e_k = e_v
        e_tm = e_v - e_k
        if abs(e_v) < 1e-9:
            palanca = "mixta"
        elif abs(e_k) >= 0.65 * abs(e_v) and abs(e_tm) < 0.5 * abs(e_v):
            palanca = "tickets"
        elif abs(e_tm) >= 0.65 * abs(e_v) and abs(e_k) < 0.5 * abs(e_v):
            palanca = "ticket_medio"
        else:
            palanca = "mixta"

        # Contexto de calendario: en el episodio y en los días pegados (puentes)
        ctx, cerca = [], []
        dias_ep = t1 - t0 + 1
        largo = dias_ep > 7
        for fl in FLAGS:
            cubre = panel.flags[fl][sl, j].mean()
            # En episodios largos solo cuenta lo que cubre al menos la mitad del periodo
            if (cubre >= 0.5) if largo else (cubre > 0):
                ctx.append(fl)
        if not largo:
            for fl in ("festivo", "evento"):
                a, b = max(0, t0 - 2), min(T, t1 + 3)
                if panel.flags[fl][a:b, j].any() and fl not in ctx:
                    cerca.append(fl)
        nombres = []
        col_ok = {"nombre_festivo": "festivo" in ctx, "nombre_campania": "campania" in ctx}
        for t in range(t0, min(t1, t0 + 60) + 1):
            for clave in ((fechas[t], s.pais, s.marca), (fechas[t], s.pais, None)):
                for col, v in panel.nombres.get(clave, {}).items():
                    if col_ok.get(col) and v not in nombres:
                        nombres.append(v)

        m_pct = _pct(float(np.nanmean((aj_v.m_lento if cambio else aj_v.m_rapido)[sl, j])))
        ifp = float(np.nanmax(if_pct[sl, j])) if if_pct is not None and np.isfinite(if_pct[sl, j]).any() else np.nan

        # --- Componentes de prioridad ---
        base_imp = max(abs(impacto), abs(proy) if np.isfinite(proy) else 0.0)
        I = base_imp / (base_imp + float(p.impacto_ref_eur))
        rel = abs(np.log1p(max(desv, -0.95))) / max(s_typ, 1e-6)
        Sv = rel / (rel + 3.0)
        dias = t1 - t0 + 1
        Pz = float(np.clip(dias / 21.0, 0.15, 1.0))
        ajuste = 1.0
        if r.signo > 0:
            ajuste *= float(p.factor_subidas)
        if r.tipo == "recuperacion":
            ajuste *= float(p.factor_recuperacion)
        if not r.abierta and cambio:
            ajuste *= 0.9
        score = 100 * (I ** float(p.peso_impacto)) * (Sv ** float(p.peso_severidad)) * (Pz ** float(p.peso_persistencia)) * ajuste

        filas.append({
            "j": j, "restaurante_id": "*" if r.tipo == "mercado" else s.restaurante_id,
            "restaurante": f"Mercado {PAISES.get(s.pais, s.pais)}" if r.tipo == "mercado" else s.nombre,
            "marca": "Todas" if r.tipo == "mercado" else s.marca, "pais": s.pais, "provincia": "" if r.tipo == "mercado" else s.provincia,
            "zona": "" if r.tipo == "mercado" else s.zona, "tipologia": "" if r.tipo == "mercado" else s.tipologia,
            "canal": "Todos los canales" if s.canal == TOTAL else s.canal,
            "metrica": "ventas", "tipo_alerta": r.tipo, "direccion": "subida" if r.signo > 0 else "caída",
            "fecha_inicio": fechas[t0], "fecha_fin": fechas[t1], "fecha_deteccion": fechas[int(r.t_det)],
            "dias": dias, "estado": "abierta" if r.abierta else "cerrada",
            "real_eur": round(real, 2), "esperado_eur": round(esperado, 2),
            "desviacion_pct": round(100 * desv, 1), "impacto_eur": round(impacto, 2),
            "desviacion_actual_pct": round(100 * pct_actual, 1) if np.isfinite(pct_actual) else np.nan,
            "impacto_proyectado_4s_eur": round(proy, 2) if np.isfinite(proy) else np.nan,
            "rareza": round(float(r.rareza), 2), "severidad": round(Sv, 3), "persistencia": round(Pz, 3),
            "comp_impacto": round(I, 3), "score": round(score, 1),
            "palanca": palanca, "tickets_pct": round(100 * _pct(e_k), 1), "ticket_medio_pct": round(100 * _pct(e_tm), 1),
            "comparables_pct": round(100 * m_pct, 1), "grupo_comparables": r.grupo, "n_restaurantes": n_rest,
            "calendario": ", ".join(ctx), "calendario_cerca": ", ".join(cerca), "calendario_nombres": "; ".join(nombres[:3]),
            "if_percentil": round(ifp, 4) if np.isfinite(ifp) else np.nan,
            "dia_semana": DIAS[fechas[t0].dayofweek],
            "t_ini": t0, "t_fin": t1,
        })
    al = pd.DataFrame(filas)

    # Historial: episodios previos en la misma serie en los últimos 12 meses (series "ruidosas")
    al = al.sort_values(["j", "fecha_inicio"]).reset_index(drop=True)
    hist = []
    for _, g in al.groupby("j"):
        f = g.fecha_inicio.values
        hist.extend([int(((f < x) & (f >= x - np.timedelta64(365, "D"))).sum()) for x in f])
    al["alertas_previas_12m"] = hist

    al = _agrupar(al)
    al = _confianza(al, cfg)
    al["prioridad"] = np.where(al.score >= float(p.umbral_alta), "Alta",
                               np.where(al.score >= float(p.umbral_media), "Media", "Baja"))
    al = al.sort_values("score", ascending=False).reset_index(drop=True)
    al.insert(0, "alerta_id", [f"A{i + 1:05d}" for i in range(len(al))])
    mapa = dict(zip(al["k_"], al["alerta_id"]))
    al["agrupada_en"] = al["padre_"].map(mapa).fillna("")
    al["canales_afectados"] = al["hijos_"].map(lambda ks: ", ".join(ks) if isinstance(ks, list) else "")
    return al.drop(columns=["k_", "padre_", "hijos_"])


def _agrupar(al: pd.DataFrame) -> pd.DataFrame:
    """Evita duplicados: si cae el restaurante entero, una alerta (con sus canales); si es un solo canal, la del canal."""
    al = al.copy()
    al["k_"] = np.arange(len(al))
    al["padre_"] = np.nan
    al["hijos_"] = None
    al["hijos_"] = al["hijos_"].astype(object)
    fam = np.where(al.tipo_alerta == "puntual", "p", np.where(al.tipo_alerta == "mercado", "m", "c"))
    al["fam_"] = fam
    for (rid, f, dr), g in al[al.fam_ != "m"].groupby(["restaurante_id", "fam_", "direccion"]):
        tot = g[g.canal == "Todos los canales"]
        can = g[g.canal != "Todos los canales"]
        if tot.empty or can.empty:
            continue
        for it in tot.itertuples():
            margen = 0 if f == "p" else 10
            sol = can[(can.t_ini <= it.t_fin + margen) & (can.t_fin >= it.t_ini - margen)]
            sol = sol[sol.padre_.isna()]
            if sol.empty:
                continue
            if len(sol) == 1 and abs(sol.impacto_eur.iloc[0]) >= 0.6 * abs(it.impacto_eur):
                # El problema está concentrado en un canal: manda la alerta del canal
                al.loc[it.Index, "padre_"] = sol.k_.iloc[0]
            else:
                al.loc[sol.index, "padre_"] = it.k_
                uno = sol.loc[sol.impacto_eur.abs().groupby(sol.canal).idxmax()].sort_values("canal")
                al.at[it.Index, "hijos_"] = [f"{c} ({v:+.0f} %)".replace("-", "−") for c, v in zip(uno.canal, uno.desviacion_pct)]
    # Mercado: un mismo día puede verse en varios canales del país -> una sola alerta principal
    mer = al[al.fam_ == "m"]
    for _, g in mer.groupby("pais"):
        g = g.sort_values("t_ini")
        usados = set()
        for it in g.itertuples():
            if it.Index in usados:
                continue
            sol = g[(g.t_ini <= it.t_fin + 1) & (g.t_fin >= it.t_ini - 1)]
            usados.update(sol.index)
            if len(sol) > 1:
                lider = sol.impacto_eur.abs().idxmax()
                tot = sol[sol.canal == "Todos los canales"]
                lider = tot.index[0] if len(tot) else lider
                otros = sol.drop(index=lider)
                al.loc[otros.index, "padre_"] = al.loc[lider, "k_"]
                al.at[lider, "hijos_"] = [f"{c} ({v:+.0f} %)".replace("-", "−") for c, v in zip(otros.canal, otros.desviacion_pct)]
    return al.drop(columns=["fam_"])


def _confianza(al: pd.DataFrame, cfg: Cfg) -> pd.DataFrame:
    """Confianza de que la alerta sea real (no ruido): Alta / Media / Baja, con el motivo."""
    d = cfg.deteccion
    conf, motivo = [], []
    for r in al.itertuples():
        puntos, m = 0, []
        if r.tipo_alerta == "puntual":
            if r.rareza >= 1.5 * float(d.z_puntual):
                puntos += 1; m.append("desviación muy poco habitual")
        elif r.tipo_alerta != "mercado":
            if r.dias >= 14:
                puntos += 1; m.append("lleva dos semanas o más")
        else:
            puntos += 1; m.append(f"visto en {r.n_restaurantes} restaurantes a la vez")
        if np.isfinite(r.if_percentil) and r.if_percentil >= 0.99:
            puntos += 1; m.append("confirmada por el segundo modelo")
        if r.calendario_cerca:
            puntos -= 1; m.append("pegada a festivo o evento (posible puente)")
        if r.alertas_previas_12m >= 8:
            puntos -= 1; m.append("serie con muchas alertas previas")
        conf.append("Alta" if puntos >= 2 else "Media" if puntos >= 1 else "Baja")
        motivo.append("; ".join(m))
    al["confianza"], al["confianza_motivo"] = conf, motivo
    return al
