"""Carga de datos, adaptación al esquema canónico y construcción del panel.

Esquema canónico (lo único que el resto del código conoce):
  ventas        restaurante_id · fecha · canal · ventas · tickets
  restaurantes  restaurante_id · nombre · marca · pais · provincia · zona · tipologia · fecha_apertura · fecha_cierre
  calendario    fecha · pais · [marca] · festivo · no_lectivo · evento · campania  (indicadores 0/1)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAIZ, Cfg

FLAGS = ["festivo", "no_lectivo", "evento", "campania"]
TOTAL = "TOTAL"


def _resolver(ruta: str | Path) -> Path:
    p = Path(ruta)
    return p if p.is_absolute() else RAIZ / p


def _renombrar(df: pd.DataFrame, mapeo: dict, obligatorias: list[str], tabla: str) -> pd.DataFrame:
    inv = {origen: canon for canon, origen in mapeo.items() if origen in df.columns}
    df = df.rename(columns=inv)
    faltan = [c for c in obligatorias if c not in df.columns]
    if faltan:
        raise ValueError(f"[{tabla}] faltan columnas {faltan}. Revisa datos.columnas.{tabla} en la configuración. "
                         f"Columnas encontradas: {list(df.columns)}")
    return df


def agregar_tickets(tickets: pd.DataFrame, col_fecha_hora: str = "fecha_hora", col_importe: str = "importe",
                    tramos: bool = False) -> pd.DataFrame:
    """Agrega datos a nivel de ticket a restaurante·fecha·canal (y tramo horario si `tramos`)."""
    t = tickets.copy()
    ts = pd.to_datetime(t[col_fecha_hora])
    t["fecha"] = ts.dt.normalize()
    claves = ["restaurante_id", "fecha", "canal"]
    if tramos:
        t["tramo"] = pd.cut(ts.dt.hour, [-1, 11, 16, 20, 24],
                            labels=["Desayuno", "Comida", "Merienda", "Cena"]).astype(str)
        claves.append("tramo")
    out = t.groupby(claves, observed=True).agg(ventas=(col_importe, "sum"), tickets=(col_importe, "size")).reset_index()
    out["ventas"] = out["ventas"].round(2)
    return out


def cargar_datos(cfg: Cfg) -> dict:
    """Lee los CSV/Parquet de `cfg.datos.dir` y los devuelve en el esquema canónico."""
    d = _resolver(cfg.datos.dir)

    def leer(nombre: str) -> pd.DataFrame | None:
        for ext in (".csv", ".parquet"):
            p = d / f"{nombre}{ext}"
            if p.exists():
                return pd.read_csv(p) if ext == ".csv" else pd.read_parquet(p)
        return None

    cols = cfg.datos.columnas
    ventas = leer("ventas")
    if ventas is None:
        raise FileNotFoundError(f"No encuentro ventas.csv en {d}. Genera datos con `vigia generar` o ajusta datos.dir.")
    if cfg.datos.get("nivel_ticket", False):
        ventas = agregar_tickets(ventas)
    ventas = _renombrar(ventas, dict(cols.ventas), ["restaurante_id", "fecha", "canal", "ventas", "tickets"], "ventas")
    ventas["fecha"] = pd.to_datetime(ventas["fecha"])
    ventas["restaurante_id"] = ventas["restaurante_id"].astype(str)
    ventas["canal"] = ventas["canal"].astype(str)
    ventas = (ventas.groupby(["restaurante_id", "fecha", "canal"], as_index=False)[["ventas", "tickets"]].sum())

    rest = leer("restaurantes")
    if rest is None:
        rest = pd.DataFrame({"restaurante_id": sorted(ventas.restaurante_id.unique())})
    rest = _renombrar(rest, dict(cols.restaurantes), ["restaurante_id"], "restaurantes")
    rest["restaurante_id"] = rest["restaurante_id"].astype(str)
    for c, defecto in [("nombre", None), ("marca", "N/D"), ("pais", "N/D"), ("provincia", "N/D"),
                       ("zona", "N/D"), ("tipologia", "N/D")]:
        if c not in rest.columns:
            rest[c] = rest["restaurante_id"] if defecto is None else defecto
    for c in ("fecha_apertura", "fecha_cierre"):
        rest[c] = pd.to_datetime(rest[c]) if c in rest.columns else pd.NaT

    cal = leer("calendario")
    if cal is None:
        cal = pd.DataFrame({"fecha": pd.to_datetime(sorted(ventas.fecha.unique()))})
    cal = _renombrar(cal, dict(cols.calendario), ["fecha"], "calendario")
    cal["fecha"] = pd.to_datetime(cal["fecha"])
    for f in FLAGS:
        cal[f] = cal[f].fillna(0).astype(int).clip(0, 1) if f in cal.columns else 0

    etiq = leer("etiquetas")
    if etiq is not None:
        for c in ("fecha_inicio", "fecha_fin"):
            etiq[c] = pd.to_datetime(etiq[c])
        etiq["restaurante_id"] = etiq["restaurante_id"].astype(str)
    return {"ventas": ventas, "restaurantes": rest, "calendario": cal, "etiquetas": etiq}


@dataclass
class Panel:
    """Datos en forma de matrices (fechas × series). Una serie = restaurante × canal (incluye TOTAL)."""
    fechas: pd.DatetimeIndex
    series: pd.DataFrame                 # una fila por serie, con el maestro del restaurante
    V: np.ndarray                        # ventas  (T, S), NaN = cerrado / sin dato
    K: np.ndarray                        # tickets (T, S)
    flags: dict = field(default_factory=dict)   # nombre -> (T, S) 0/1
    nombres: dict = field(default_factory=dict)  # textos de calendario por (fecha, pais, marca)

    @property
    def T(self) -> int:
        return len(self.fechas)

    @property
    def S(self) -> int:
        return len(self.series)


def construir_panel(datos: dict) -> Panel:
    ventas, rest, cal = datos["ventas"], datos["restaurantes"], datos["calendario"]
    fechas = pd.date_range(ventas.fecha.min(), ventas.fecha.max(), freq="D")

    total = ventas.groupby(["restaurante_id", "fecha"], as_index=False)[["ventas", "tickets"]].sum()
    total["canal"] = TOTAL
    todo = pd.concat([ventas, total], ignore_index=True)
    todo["serie_id"] = todo.restaurante_id + "|" + todo.canal

    V = todo.pivot(index="fecha", columns="serie_id", values="ventas").reindex(fechas)
    K = todo.pivot(index="fecha", columns="serie_id", values="tickets").reindex(fechas)
    series = (todo[["serie_id", "restaurante_id", "canal"]].drop_duplicates()
              .set_index("serie_id").loc[V.columns].reset_index()
              .merge(rest, on="restaurante_id", how="left"))

    # Días fuera del periodo de actividad del restaurante -> NaN (no son ceros anómalos)
    f = fechas.values[:, None]
    ap = series.fecha_apertura.values[None, :]
    ci = series.fecha_cierre.values[None, :]
    fuera = (~pd.isna(ap) & (f < ap)) | (~pd.isna(ci) & (f > ci))
    Vv, Kv = V.values.astype(float), K.values.astype(float)
    # Dentro del periodo de actividad, un día sin fila se interpreta como 0 ventas entre el primer y último dato
    dato = ~np.isnan(Vv)
    primero = np.where(dato.any(0), dato.argmax(0), len(fechas))
    ultimo = np.where(dato.any(0), len(fechas) - 1 - dato[::-1].argmax(0), -1)
    idx = np.arange(len(fechas))[:, None]
    hueco = np.isnan(Vv) & (idx > primero[None, :]) & (idx < ultimo[None, :])
    Vv[hueco], Kv[hueco] = 0.0, 0.0
    Vv[fuera], Kv[fuera] = np.nan, np.nan

    # Indicadores de calendario por serie
    por_marca = "marca" in cal.columns
    claves = ["pais", "marca"] if por_marca else (["pais"] if "pais" in cal.columns else [])
    flags = {}
    for fl in FLAGS:
        M = np.zeros((len(fechas), len(series)))
        if claves:
            piv = cal.pivot_table(index="fecha", columns=claves, values=fl, aggfunc="max").reindex(fechas).fillna(0)
            for j, s in enumerate(series.itertuples(index=False)):
                k = (s.pais, s.marca) if por_marca else s.pais
                if k in piv.columns:
                    M[:, j] = piv[k].values
        else:
            M[:] = cal.set_index("fecha")[fl].reindex(fechas).fillna(0).values[:, None]
        flags[fl] = M

    nombres = {}
    for col in ("nombre_festivo", "nombre_campania"):
        if col in cal.columns:
            sub = cal[cal[col].fillna("") != ""]
            for r in sub.itertuples(index=False):
                clave = (r.fecha, getattr(r, "pais", None), getattr(r, "marca", None) if por_marca else None)
                nombres.setdefault(clave, {})[col] = getattr(r, col)
    return Panel(fechas=fechas, series=series, V=Vv, K=Kv, flags=flags, nombres=nombres)
