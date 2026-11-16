"""Calibración de umbrales con etiquetas (cuando existan) y validación temporal.

Estrategia honesta: los umbrales se eligen maximizando F1 en la PRIMERA parte del histórico y se
informa el F1 en la SEGUNDA, que el calibrador no ha visto. El patrón esperado no se toca: solo los
umbrales de decisión, así que es rápido (no se recalcula la parte cara).
"""
from __future__ import annotations

import copy
from pathlib import Path

import pandas as pd
import yaml

from . import baseline, detect, evaluate, prioritize
from .config import RAIZ, Cfg, _envolver
from .io import cargar_datos, construir_panel

REJILLA = {
    "z_puntual": [3.0, 3.25, 3.5, 3.75, 4.0, 4.5, 5.0],
    "desviacion_min_pct": [0.08, 0.12, 0.16],
    "cusum_h_rapido": [7.0, 9.0, 12.0],
    "cusum_h_lento": [9.0, 12.0, 16.0],
    "cambio_min_pct": [0.05, 0.07, 0.09],
    "cambio_min_lento_pct": [0.08, 0.10, 0.13],
    "persistencia_min_dias": [4, 5, 6],
    "z_mercado": [4.0, 5.0, 6.0],
}


def _f1_tramo(alertas: pd.DataFrame, etiquetas: pd.DataFrame, cfg: Cfg, desde, hasta) -> dict:
    al = alertas[(alertas.fecha_inicio >= desde) & (alertas.fecha_inicio < hasta)]
    et = etiquetas[(etiquetas.fecha_inicio >= desde) & (etiquetas.fecha_inicio < hasta)]
    if al.empty or et.empty:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    return evaluate.evaluar(al, et, cfg)["global"]


def calibrar(cfg: Cfg, fraccion_entrenamiento: float = 0.6, verbose: bool = True) -> dict:
    datos = cargar_datos(cfg)
    etiquetas = datos.get("etiquetas")
    if etiquetas is None:
        raise ValueError("No hay etiquetas.csv: no se puede calibrar por F1. Usa los umbrales por defecto y revisión experta.")
    panel = construir_panel(datos)
    aj_v = baseline.ajustar_metrica(panel.V, panel, cfg)
    aj_k = baseline.ajustar_metrica(panel.K, panel, cfg)
    ini, fin = etiquetas.fecha_inicio.min(), panel.fechas[-1] + pd.Timedelta(days=1)
    corte = ini + (fin - ini) * fraccion_entrenamiento

    def correr(c: Cfg) -> pd.DataFrame:
        ep = detect.detectar(panel, aj_v, c)
        return prioritize.medir(panel, aj_v, aj_k, ep, None, c)

    def puntuar(c: Cfg) -> tuple[float, float]:
        al = correr(c)
        return (_f1_tramo(al, etiquetas, c, ini, corte)["f1"], _f1_tramo(al, etiquetas, c, corte, fin)["f1"])

    mejor = copy.deepcopy(dict(cfg))
    f1_ent, f1_val = puntuar(_envolver(mejor))
    base = {"entrenamiento": f1_ent, "validacion": f1_val}
    if verbose:
        print(f"Corte temporal: {corte.date()} · por defecto -> F1 entrenamiento {f1_ent:.3f} · validación {f1_val:.3f}")
    for pasada in range(2):
        for param, valores in REJILLA.items():
            for v in valores:
                if v == mejor["deteccion"][param]:
                    continue
                prueba = copy.deepcopy(mejor)
                prueba["deteccion"][param] = v
                f_ent, f_val = puntuar(_envolver(prueba))
                if f_ent > f1_ent + 1e-4:
                    mejor, f1_ent, f1_val = prueba, f_ent, f_val
                    if verbose:
                        print(f"  pasada {pasada + 1}: {param} = {v} -> F1 entrenamiento {f_ent:.3f} · validación {f_val:.3f}")
    cambios = {k: mejor["deteccion"][k] for k in REJILLA if mejor["deteccion"][k] != cfg.deteccion[k]}
    return {"corte": str(corte.date()), "por_defecto": base,
            "calibrado": {"entrenamiento": f1_ent, "validacion": f1_val}, "cambios": cambios}


def guardar(resultado: dict, ruta: str | Path = "config/calibrado.yaml") -> Path:
    p = Path(ruta)
    p = p if p.is_absolute() else RAIZ / p
    cab = (f"# Umbrales calibrados por F1 (corte temporal {resultado['corte']}).\n"
           f"# F1 validación: por defecto {resultado['por_defecto']['validacion']:.3f} -> "
           f"calibrado {resultado['calibrado']['validacion']:.3f}\n")
    p.write_text(cab + yaml.safe_dump({"deteccion": resultado["cambios"]}, allow_unicode=True), encoding="utf-8")
    return p
