"""Calibración de los umbrales de la definición con validación temporal (`vigia calibrar`).

Sin etiquetas: se mide con el banco de pruebas (anomalías inyectadas en los datos reales y trampas).

Regla de elección, fijada antes de mirar resultados:
  1. Ajuste: hasta el 31/03/2026. Validación: del 01/04 al 31/08/2026. Septiembre no se lee.
  2. Nota de cada combinación: media del F1 con tipo en todas las semillas y cantidades de inyección del ajuste. Cada
     alerta que no es inyectada cuenta como fallo (también las anomalías reales sin etiquetar): es una nota prudente.
  3. Solo compiten las que dan como mucho `MAX_ALERTAS_DIA` alertas al día en los datos sin tocar.
  4. Zona estable: de las que quedan a menos de `MARGEN` de la mejor, gana la de mejor media con sus vecinas de la
     rejilla (no el máximo); si empatan, la más parecida a la actual.
  5. Se adopta solo si en la validación, con otras semillas, mejora a la actual en al menos `MEJORA_MIN`. Si no, se
     queda la actual.
"""
from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from . import banco, reto
from .config import RAIZ

AJUSTE = ("2023-08-05", "2026-03-31")
VALIDACION = ("2026-04-01", "2026-08-31")
REJILLA = {"umbral_z": (3.0, 3.5, 4.0, 4.5, 5.0), "banda_log": (0.3, 0.4, 0.5, 0.6, 0.7),
           "compartido": (0.5, 1.0, 2.0),                       # veces los umbrales de día compartido actuales
           "ventana": ((6, None), (8, None), (10, None), (8, 364))}   # (semanas de lo esperado, días de variabilidad)
SEMILLAS_AJUSTE, SEMILLAS_VALIDACION = (11, 12), (21, 22, 23)
CANTIDADES = (800, 2400)                                        # días inyectados en el ajuste
CANTIDADES_VALIDACION = (200, 600)                              # misma densidad aproximada en 5 meses
MAX_ALERTAS_DIA = 25.0
MARGEN, MEJORA_MIN = 0.01, 0.005
EJES = list(REJILLA)


def recortar(D: reto.Datos, hasta: str) -> reto.Datos:
    """Los datos hasta una fecha: lo posterior no existe."""
    n = int(np.searchsorted(D.fechas, pd.Timestamp(hasta), side="right"))
    cambios = {}
    if D.panel is not None:
        p = D.panel
        cambios["panel"] = replace(p, fechas=p.fechas[:n], V=p.V[:n], K=p.K[:n], flags={k: v[:n] for k, v in p.flags.items()},
                                   calendario={k: v[:n] for k, v in p.calendario.items()})
    return replace(D, fechas=D.fechas[:n], V=D.V[:n], K=D.K[:n], cal={k: v[:n] for k, v in D.cal.items()}, **cambios)


def actual() -> dict:
    return {"umbral_z": reto.UMBRAL_Z, "banda_log": reto.BANDA_LOG, "compartido": 1.0, "ventana": (reto.SEMANAS, reto.VENTANA_ESCALA)}


def combinaciones() -> list[dict]:
    return [dict(zip(EJES, v)) for v in itertools.product(*REJILLA.values())]


def _referencia(D: reto.Datos, ventana: tuple) -> reto.Resultado:
    semanas, dias = ventana
    return reto.referencia_historica(D, semanas=semanas, min_semanas=max(2, min(reto.MIN_SEMANAS, semanas - 1)), ventana_escala=dias)


def alertas(res: reto.Resultado, c: dict, desde: str, hasta: str) -> pd.DataFrame:
    f = c["compartido"]
    a = reto.alertas_historicas(res, umbral_z=c["umbral_z"], banda=(float(np.exp(-c["banda_log"])), float(np.exp(c["banda_log"]))),
                                frac_comunidad=min(1.0, reto.NEUTRO_COMUNIDAD * f), frac_espana=min(1.0, reto.NEUTRO_ESPANA * f))
    return a[(a.fecha >= desde) & (a.fecha <= hasta)]


def _f1(a: pd.DataFrame, clave: pd.DataFrame) -> dict:
    k = ["restaurante_id", "canal", "fecha", "tipo"]
    ok = len(a[k].merge(clave[k], on=k))
    p, r = ok / max(len(a), 1), ok / max(len(clave), 1)
    return {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if ok else 0.0}


def probar(D: reto.Datos, tramo: tuple, combos: list[dict], semillas: tuple, cantidades: tuple, log=lambda *_: None) -> pd.DataFrame:
    """Una fila por combinación: F1 medio y su dispersión, alertas al día y trampas con alerta. Determinista."""
    desde, hasta = tramo
    dias = (pd.Timestamp(hasta) - max(pd.Timestamp(desde), D.fechas[0])).days + 1
    filas = [{**c, "f1s": [], "ps": [], "rs": [], "trampas": []} for c in combos]
    grupos: dict = {}
    for i, c in enumerate(combos):
        grupos.setdefault(c["ventana"], []).append(i)
    for v, idx in grupos.items():
        res = _referencia(D, v)
        for i in idx:
            a = alertas(res, combos[i], desde, hasta)
            filas[i]["alertas_dia"] = len(a) / dias
            for canal in reto.CANALES:
                filas[i][f"dia_{canal}"] = float((a.canal == canal).sum() / dias)
    base = reto.referencia_historica(D)
    # Inyectar solo dentro del tramo: lo de antes es histórico limpio
    fuera = D.fechas < pd.Timestamp(desde)
    base.explicado = base.explicado | fuera[:, None]
    for s, n in itertools.product(semillas, cantidades):
        D2, clave, trampas = banco.inyectar(D, base, semilla=s, n=n)
        for v, idx in grupos.items():
            res = _referencia(D2, v)
            for i in idx:
                a = alertas(res, combos[i], desde, hasta)
                m = _f1(a, clave)
                filas[i]["f1s"].append(m["f1"])
                filas[i]["ps"].append(m["precision"])
                filas[i]["rs"].append(m["recall"])
                k = ["restaurante_id", "canal", "fecha"]
                t = trampas[(trampas.fecha >= desde) & (trampas.fecha <= hasta) & (trampas.trampa != "deriva_lenta")]
                filas[i]["trampas"].append(len(a[k].merge(t[k], on=k)) / max(len(t), 1))
        log(f"  semilla {s}, {n} inyectadas: hecho")
    out = []
    for f in filas:
        x = {k: v for k, v in f.items() if k not in ("f1s", "ps", "rs", "trampas")}
        x.update(f1=np.mean(f["f1s"]), f1_min=np.min(f["f1s"]), f1_max=np.max(f["f1s"]), precision=np.mean(f["ps"]), recall=np.mean(f["rs"]),
                 trampas=np.mean(f["trampas"]))
        out.append(x)
    return pd.DataFrame(out)


def elegir(tabla: pd.DataFrame, ref: dict, max_dia: float = MAX_ALERTAS_DIA, margen: float = MARGEN) -> dict:
    """La combinación de la zona estable, según la regla de arriba."""
    pos = {e: {v: i for i, v in enumerate(REJILLA[e])} for e in EJES}
    t = tabla[tabla.alertas_dia <= max_dia]
    if t.empty:
        return ref
    f1 = {tuple(r[e] for e in EJES): r["f1"] for r in t.to_dict("records")}
    orden = {k: tuple(pos[e][k[i]] for i, e in enumerate(EJES)) for k in f1}

    def vecinas(k):                                  # un paso en un solo eje ordenado; la ventana no tiene orden
        return [o for o in f1 if o[3] == k[3] and sum(abs(orden[o][i] - orden[k][i]) for i in range(3)) <= 1]
    zona = [k for k in f1 if f1[k] >= max(f1.values()) - margen]
    nota = {k: round(float(np.mean([f1[o] for o in vecinas(k)])), 4) for k in zona}
    r = tuple(ref[e] for e in EJES)

    def lejos(k):
        return sum(abs(orden[k][i] - pos[e].get(r[i], 0)) for i, e in enumerate(EJES[:3])) + (k[3] != r[3])
    mejor = min(zona, key=lambda k: (-nota[k], lejos(k), str(k)))
    return dict(zip(EJES, mejor))


def calibrar(D: reto.Datos, log=print, rejilla: list[dict] | None = None, semillas: tuple = SEMILLAS_AJUSTE, cantidades: tuple = CANTIDADES,
             semillas_val: tuple = SEMILLAS_VALIDACION, cantidades_val: tuple = CANTIDADES_VALIDACION,
             ajuste: tuple = AJUSTE, validacion: tuple = VALIDACION) -> dict:
    ref, combos = actual(), rejilla or combinaciones()
    if ref not in combos:
        combos = [*combos, ref]
    log(f"Ajuste {ajuste[0]} a {ajuste[1]}: {len(combos)} combinaciones")
    tabla = probar(recortar(D, ajuste[1]), ajuste, combos, semillas, cantidades, log)
    candidata = elegir(tabla, ref)
    log(f"Validación {validacion[0]} a {validacion[1]}")
    val = probar(recortar(D, validacion[1]), validacion, [ref] if candidata == ref else [ref, candidata], semillas_val, cantidades_val, log)
    mejora = float(val.f1.iloc[-1] - val.f1.iloc[0])
    adopta = candidata != ref and mejora >= MEJORA_MIN
    return {"tabla": tabla, "validacion": val, "actual": ref, "candidata": candidata, "mejora": mejora, "adopta": adopta,
            "elegida": candidata if adopta else ref}


def a_config(c: dict) -> dict:
    semanas, dias = c["ventana"]
    return {"umbral_z": c["umbral_z"], "banda_log": c["banda_log"], "neutro_comunidad": round(reto.NEUTRO_COMUNIDAD * c["compartido"], 4),
            "neutro_espana": round(reto.NEUTRO_ESPANA * c["compartido"], 4), "neutro_min_locales": reto.NEUTRO_MIN_LOCALES,
            "semanas": semanas, "min_semanas": max(2, min(reto.MIN_SEMANAS, semanas - 1)), "ventana_escala": dias}


def resumen(r: dict) -> str:
    def fila(n, x):
        return (f"{n:22s} F1 {x.f1:.3f} ({x.f1_min:.3f}–{x.f1_max:.3f}) · P {x.precision:.3f} · R {x.recall:.3f} · "
                f"{x.alertas_dia:.1f} alertas/día (" + ", ".join(f"{c} {x[f'dia_{c}']:.1f}" for c in reto.CANALES) + f") · trampas {x.trampas:.1%}")
    t = r["tabla"]

    def busca(c):
        return t[np.logical_and.reduce([[a == c[e] for a in t[e]] for e in EJES])].iloc[0]
    L = ["AJUSTE", fila("actual", busca(r["actual"])), fila("candidata", busca(r["candidata"])),
         fila("mejor nota (no se usa)", t[t.alertas_dia <= MAX_ALERTAS_DIA].sort_values("f1").iloc[-1]), f"  actual: {r['actual']}", f"  candidata: {r['candidata']}",
         "", "VALIDACIÓN", fila("actual", r["validacion"].iloc[0])]
    if len(r["validacion"]) > 1:
        L.append(fila("candidata", r["validacion"].iloc[1]))
    L += ["", f"Mejora en validación: {r['mejora']:+.4f} (mínimo {MEJORA_MIN}). " + ("Se adopta la candidata." if r["adopta"] else "Se mantiene la actual."),
          f"Configuración: {a_config(r['elegida'])}",
          "", "La nota es prudente: las anomalías reales sin etiquetar cuentan como fallos. Sirve para comparar variantes, no es un resultado."]
    return "\n".join(L)


def argumentos(p: argparse.ArgumentParser) -> None:
    p.add_argument("--datos", default="data/rbe", help="carpeta con los datos del reto")
    p.add_argument("--salida", default="outputs/rbe", help="carpeta de resultados (fuera de git)")


def comando(cfg, a) -> int:
    r = calibrar(reto.cargar(RAIZ / a.datos, cfg))
    out = Path(RAIZ / a.salida)
    out.mkdir(parents=True, exist_ok=True)
    r["tabla"].sort_values("f1", ascending=False).round(4).to_csv(out / "calibracion.csv", index=False)
    (out / "calibracion.json").write_text(json.dumps({"adopta": r["adopta"], "mejora": round(r["mejora"], 4), "config": a_config(r["elegida"]),
                                                      "validacion": r["validacion"].round(4).to_dict("records")}, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    texto = resumen(r)
    (out / "calibracion.txt").write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0
