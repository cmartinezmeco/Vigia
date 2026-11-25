"""La entrega del reto: `anomalias.csv` con el formato exacto y pasado por el validador oficial.

    vigia entrega                                  # -> outputs/rbe/anomalias.csv (fuera de git)
    vigia entrega --sin-modelo                     # solo la definición, sin XGBoost

- Columnas: restaurante_id, canal, fecha, tipo, score, impacto_estimado_eur, prioridad, explicacion, recomendacion.
- CSV UTF-8 separado por comas, punto decimal, fecha AAAA-MM-DD, tipo sin tilde y score en todas las filas.
- Una fila por restaurante, canal y día, ordenadas por score de mayor a menor con desempate estable
  (restaurante, canal y fecha): dos ejecuciones dan un fichero idéntico.
- Si `validar_entrega.py` está en `data/rbe/`, se ejecuta al final. El validador no se copia al repositorio.

La prioridad es provisional (por impacto en euros) hasta que esté la de la issue 37.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import reto
from .config import RAIZ

COLUMNAS = ["restaurante_id", "canal", "fecha", "tipo", "score", "impacto_estimado_eur", "prioridad",
            "explicacion", "recomendacion"]
CANALES = ("sala", "domicilio", "autoking")
TIPOS = ("caida", "subida")
FECHA_MIN, FECHA_MAX = date(2023, 7, 1), date(2026, 9, 30)
PRIORIDAD_EUR = {"alta": 1000.0, "media": 300.0}        # |impacto| desde el que es alta o media (provisional)

RECOMENDACION = {
    ("caida", "sala"): "Llamar al restaurante: comprobar si hubo cierre parcial, falta de personal, avería o una "
                       "incidencia en caja o en los quioscos ese día.",
    ("caida", "domicilio"): "Revisar con el restaurante y las plataformas de reparto si el local estuvo pausado, "
                            "faltaron repartidores o hubo una caída del servicio.",
    ("caida", "autoking"): "Comprobar si el autoking estuvo cerrado o con incidencias: obras, avería del interfono "
                           "o de la caja.",
    ("subida", "sala"): "Confirmar si hubo un evento cercano o un grupo grande y revisar si faltó producto o personal.",
    ("subida", "domicilio"): "Confirmar si hubo una promoción de la plataforma o un pedido grande y revisar los "
                             "tiempos de entrega.",
    ("subida", "autoking"): "Confirmar si hubo un evento o un corte de tráfico cercano y revisar los tiempos de "
                            "servicio.",
}


# ---------------------------------------------------------------- generar
def _detectar(D: reto.Datos, usar_modelo: bool, umbral_z: float) -> pd.DataFrame:
    res = reto.referencia_historica(D)
    a = reto.alertas_historicas(res, umbral_z=umbral_z)
    if usar_modelo and len(a):
        from . import clasificador
        det = clasificador.detectar(D, verbose=False)
        a = clasificador.alertas(D, det)
    return reto.contexto_previo(res, a)


def prioridad(impacto: pd.Series) -> pd.Series:
    """Provisional hasta la issue 37: por el impacto en euros del día."""
    x = impacto.abs()
    return pd.Series(np.where(x >= PRIORIDAD_EUR["alta"], "alta",
                              np.where(x >= PRIORIDAD_EUR["media"], "media", "baja")), index=impacto.index)


def recomendacion(df: pd.DataFrame) -> pd.Series:
    out = [RECOMENDACION[(t, c)] for t, c in zip(df.tipo, df.canal)]
    if "metrica" in df:
        out = [r + (" Los tickets se mueven más que las ventas: revisar también el ticket medio." if m == "tickets"
                    else "") for r, m in zip(out, df.metrica)]
    return pd.Series(out, index=df.index)


def formatear(a: pd.DataFrame, periodo: tuple[str, str] | None = ("2023-08-05", "2026-09-30")) -> pd.DataFrame:
    """De las alertas del detector a la tabla de la entrega: columnas, tipos, filtro de periodo y orden estable."""
    df = a.copy()
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.strftime("%Y-%m-%d")
    if periodo:
        df = df[df.fecha.between(*periodo)]
    df = df[df.canal.isin(CANALES) & df.tipo.isin(TIPOS)]
    df = df.drop_duplicates(["restaurante_id", "canal", "fecha"], keep="first")
    df["score"] = pd.to_numeric(df["score"], errors="coerce").fillna(0).round(4)
    df["impacto_estimado_eur"] = pd.to_numeric(df.get("impacto_estimado_eur", 0.0), errors="coerce").fillna(0).round(2)
    df["prioridad"] = prioridad(df["impacto_estimado_eur"])
    if "explicacion" not in df:
        df["explicacion"] = reto.explicar(df) if {"metrica", "desviacion_pct", "ventas_esperadas"} <= set(df) else ""
    if "contexto" in df:
        df["explicacion"] = [e + (f". {c}" if c else "") for e, c in zip(df.explicacion, df.contexto.fillna(""))]
    df["recomendacion"] = recomendacion(df)
    df = df.sort_values(["score", "restaurante_id", "canal", "fecha"], ascending=[False, True, True, True],
                        kind="mergesort")
    return df[COLUMNAS].reset_index(drop=True)


def escribir(df: pd.DataFrame, ruta: str | Path) -> Path:
    """CSV UTF-8, separado por comas, punto decimal y saltos de línea \\n (idéntico en Windows y Linux)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    return ruta


# ---------------------------------------------------------------- comprobar
_RE_ID = re.compile(r"R(\d{3})")
_RE_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


def comprobar(ruta: str | Path) -> list[str]:
    """Comprobación propia del formato (las reglas del enunciado), para no depender del validador. Lista de errores."""
    ruta = Path(ruta)
    datos = ruta.read_bytes()
    try:
        texto = datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ["el fichero no está en UTF-8"]
    primera = texto.splitlines()[0] if texto.strip() else ""
    if "," not in primera and any(s in primera for s in (";", "\t", "|")):
        return ["el separador no es la coma"]
    df = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]
    errores = [f"falta la columna '{c}'" for c in ("restaurante_id", "canal", "fecha", "tipo") if c not in df]
    if errores:
        return errores
    df = df.apply(lambda s: s.str.strip())
    ids = df.restaurante_id.str.fullmatch(_RE_ID)
    if not ids.all():
        errores.append(f"restaurante_id no válido: {df.restaurante_id[~ids].iloc[0]!r}")
    if not df.canal.isin(CANALES).all():
        errores.append(f"canal no válido: {df.canal[~df.canal.isin(CANALES)].iloc[0]!r}")
    if not df.tipo.isin(TIPOS).all():
        errores.append(f"tipo no válido (minúsculas, sin tilde): {df.tipo[~df.tipo.isin(TIPOS)].iloc[0]!r}")
    fechas_ok = df.fecha.str.fullmatch(_RE_FECHA)
    if not fechas_ok.all():
        errores.append(f"fecha no es AAAA-MM-DD: {df.fecha[~fechas_ok].iloc[0]!r}")
    else:
        f = pd.to_datetime(df.fecha, errors="coerce")
        if f.isna().any() or not f.between(pd.Timestamp(FECHA_MIN), pd.Timestamp(FECHA_MAX)).all():
            errores.append("hay fechas que no existen o fuera del periodo de los datos")
    if "score" in df:
        num = pd.to_numeric(df.score, errors="coerce")
        if num.isna().any() or df.score.str.contains(",").any():
            errores.append("score vacío o con coma decimal en alguna fila")
    if df.duplicated(["restaurante_id", "canal", "fecha"]).any():
        errores.append("hay filas repetidas para el mismo restaurante, canal y día")
    return errores


def validar_oficial(ruta: str | Path, validador: str | Path | None = None) -> tuple[bool, str] | None:
    """Ejecuta `validar_entrega.py` (si está en data/rbe/) en un proceso aparte. None si no está."""
    v = Path(validador) if validador else RAIZ / "data" / "rbe" / "validar_entrega.py"
    if not v.exists():
        return None
    # -I: aislado (no carga nada de la carpeta de datos); -X utf8: que escriba en UTF-8 también en Windows
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(v), str(Path(ruta).resolve())], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=str(v.parent))
    salida = (r.stdout + r.stderr).strip()
    return r.returncode == 0, salida                      # el validador sale con 0 solo si la entrega es válida


# ---------------------------------------------------------------- comando
def argumentos(p: argparse.ArgumentParser) -> None:
    p.add_argument("--datos", default="data/rbe", help="carpeta con los datos del reto")
    p.add_argument("--sin-modelo", action="store_true", help="solo la definición, sin XGBoost")
    p.add_argument("--umbral", type=float, default=None, help="veces la variabilidad propia (por defecto, el de reto.py)")


def generar(datos: str | Path, salida: str | Path, cfg=None, usar_modelo: bool | None = None,
            umbral_z: float | None = None) -> tuple[Path, pd.DataFrame]:
    if usar_modelo is None:
        usar_modelo = importlib.util.find_spec("xgboost") is not None
    D = reto.cargar(datos, cfg)
    a = _detectar(D, usar_modelo, umbral_z or reto.UMBRAL_Z)
    exp = dict(D.cfg.get("explicados") or {}) if D.cfg is not None else {}
    periodo = (str(exp.get("periodo_inicio") or "2023-07-01"), str(exp.get("periodo_fin") or "2026-09-30"))
    df = formatear(a, periodo)
    return escribir(df, salida), df


def comando(cfg, a) -> int:
    datos = Path(getattr(a, "datos", "data/rbe"))
    datos = datos if datos.is_absolute() else RAIZ / datos
    salida = Path(a.salida)
    salida = salida if salida.is_absolute() else RAIZ / salida
    modelo = None if not getattr(a, "sin_modelo", False) else False
    if modelo is None and importlib.util.find_spec("xgboost") is None:
        print("Aviso: xgboost no está instalado; la entrega usa solo la definición (reglas).", file=sys.stderr)
    ruta, df = generar(datos, salida, cfg, usar_modelo=modelo, umbral_z=getattr(a, "umbral", None))
    print(f"{len(df):,} alertas ({(df.tipo == 'caida').sum():,} caídas, {(df.tipo == 'subida').sum():,} subidas) → {ruta}")
    errores = comprobar(ruta)
    for e in errores:
        print(f"  Formato: {e}", file=sys.stderr)
    oficial = validar_oficial(ruta)
    if oficial is None:
        print("validar_entrega.py no está en data/rbe/: solo se ha hecho la comprobación propia.")
        return 1 if errores else 0
    ok, texto = oficial
    print(texto.splitlines()[-1] if texto else "")
    return 0 if ok and not errores else 1
