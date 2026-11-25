"""Carga de datos, adaptación al esquema canónico y construcción del panel.

Esquema canónico (lo único que el resto del código conoce):
  ventas        restaurante_id · fecha · canal · ventas · tickets
  restaurantes  restaurante_id · nombre · marca · pais · provincia · zona · tipologia · fecha_apertura · fecha_cierre
  calendario    fecha · pais · [marca] · festivo · no_lectivo · evento · campania  (indicadores 0/1)
                o, con datos de RBE, fecha · provincia · columnas propias del calendario (datos.calendario_por)

Un día sin fila es un día sin ventas: queda vacío (NaN) y no se evalúa. Nunca se rellena con cero.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAIZ, Cfg

FLAGS = ["festivo", "no_lectivo", "evento", "campania"]
TOTAL = "TOTAL"
NACIONAL = "__nacional__"        # calendario de respaldo para locales sin provincia (o con una que no está)
FICHEROS = {"ventas": "ventas", "restaurantes": "restaurantes", "calendario": "calendario", "etiquetas": "etiquetas"}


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


def _leer_csv(p: Path, cache: bool, **kw) -> pd.DataFrame:
    """Lee un CSV. Con `cache`, guarda una copia en parquet junto a los datos (carpeta .cache) y la reutiliza
    mientras el CSV no cambie: los datos de RBE pasan de unos segundos a menos de uno."""
    if not cache:
        return pd.read_csv(p, **kw)
    c = p.parent / ".cache" / f"{p.stem}.parquet"
    if c.exists() and c.stat().st_mtime >= p.stat().st_mtime:
        return pd.read_parquet(c)
    df = pd.read_csv(p, **kw)
    try:
        c.parent.mkdir(exist_ok=True)
        df.to_parquet(c, index=False)
    except Exception:  # sin pyarrow o sin permisos: se sigue sin caché
        pass
    return df


def _es_activo(col: pd.Series) -> pd.Series:
    """1 si la columna del calendario trae algo (un texto no vacío o un número distinto de 0)."""
    t = col.astype(str).str.strip().str.lower()
    return (~t.isin(["", "0", "0.0", "nan", "none", "false", "no"])).astype(int)


def cargar_datos(cfg: Cfg) -> dict:
    """Lee los CSV/Parquet de `cfg.datos.dir` y los devuelve en el esquema canónico."""
    d = _resolver(cfg.datos.dir)
    ficheros = {**FICHEROS, **dict(cfg.datos.get("ficheros") or {})}
    cache = bool(cfg.datos.get("cache_parquet", False))

    def leer(tabla: str, **kw) -> pd.DataFrame | None:
        nombre = ficheros[tabla]
        for ext in (".csv", ".parquet"):
            p = d / f"{nombre}{ext}"
            if p.exists():
                return _leer_csv(p, cache, **kw) if ext == ".csv" else pd.read_parquet(p)
        return None

    cols = cfg.datos.columnas
    ventas = leer("ventas")
    if ventas is None:
        raise FileNotFoundError(f"No encuentro {ficheros['ventas']}.csv en {d}. Genera datos con `vigia generar` "
                                "o ajusta datos.dir y datos.ficheros.")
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
    rest = rest.replace({"-": np.nan, "": np.nan})                       # «-» o vacío = sin dato en el maestro
    # Locales que están en ventas pero no en el maestro: se cargan igual, sin provincia
    faltan = sorted(set(ventas.restaurante_id) - set(rest.restaurante_id))
    if faltan:
        rest = pd.concat([rest, pd.DataFrame({"restaurante_id": faltan})], ignore_index=True)
    for c, v in dict(cfg.datos.get("restaurantes_defecto") or {}).items():
        rest[c] = rest[c].fillna(v) if c in rest.columns else v
    for c, defecto in [("nombre", None), ("marca", "N/D"), ("pais", "N/D"), ("provincia", "N/D"),
                       ("zona", "N/D"), ("tipologia", "N/D")]:
        if c not in rest.columns:
            rest[c] = rest["restaurante_id"] if defecto is None else defecto
        rest[c] = rest[c].fillna(rest["restaurante_id"] if defecto is None else defecto)   # huecos del maestro
    for c in ("fecha_apertura", "fecha_cierre"):
        rest[c] = pd.to_datetime(rest[c]) if c in rest.columns else pd.NaT

    # keep_default_na=False: en el calendario de RBE un vacío significa «no» y no debe convertirse en NaN
    cal = leer("calendario", keep_default_na=False)
    if cal is None:
        cal = pd.DataFrame({"fecha": pd.to_datetime(sorted(ventas.fecha.unique()))})
    cal = _renombrar(cal, dict(cols.calendario), ["fecha"], "calendario")
    cal["fecha"] = pd.to_datetime(cal["fecha"])
    # Indicadores canónicos derivados de columnas propias: festivo = 1 si tipo_festivo o fecha_especial traen algo
    derivados = dict(cfg.datos.get("calendario_flags") or {})
    for f in FLAGS:
        if f in derivados:
            fuentes = [c for c in derivados[f] if c in cal.columns]
            cal[f] = pd.concat([_es_activo(cal[c]) for c in fuentes], axis=1).max(axis=1) if fuentes else 0
        elif f in cal.columns:
            cal[f] = pd.to_numeric(cal[f].replace("", 0), errors="coerce").fillna(0).astype(int).clip(0, 1)
        else:
            cal[f] = 0

    etiq = leer("etiquetas")
    if etiq is not None:
        for c in ("fecha_inicio", "fecha_fin"):
            etiq[c] = pd.to_datetime(etiq[c])
        etiq["restaurante_id"] = etiq["restaurante_id"].astype(str)
    return {"ventas": ventas, "restaurantes": rest, "calendario": cal, "etiquetas": etiq,
            "calendario_por": cfg.datos.get("calendario_por"),
            "calendario_columnas": list(cfg.datos.get("calendario_columnas") or []),
            "canales_entrega": list(cfg.datos.get("canales_entrega") or [])}


def calendario_nacional(cal: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """Calendario de respaldo: para cada día y columna, el valor que tiene la mayoría de provincias."""
    out = pd.DataFrame(index=pd.DatetimeIndex(sorted(cal.fecha.unique()), name="fecha"))
    for c in columnas:
        n = cal.groupby(["fecha", c], sort=False).size().reset_index(name="n")
        moda = n.sort_values(["fecha", "n"], kind="stable").drop_duplicates("fecha", keep="last").set_index("fecha")[c]
        out[c] = moda.reindex(out.index)
    return out.reset_index()


@dataclass
class Panel:
    """Datos en forma de matrices (fechas × series). Una serie = restaurante × canal (incluye TOTAL)."""
    fechas: pd.DatetimeIndex
    series: pd.DataFrame                 # una fila por serie, con el maestro del restaurante
    V: np.ndarray                        # ventas  (T, S), NaN = día sin fila (sin ventas): no se evalúa
    K: np.ndarray                        # tickets (T, S)
    flags: dict = field(default_factory=dict)   # nombre -> (T, S) 0/1
    nombres: dict = field(default_factory=dict)  # textos de calendario por (fecha, pais, marca)
    calendario: dict = field(default_factory=dict)  # columna del calendario de RBE -> (T, S), por provincia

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

    # Días fuera del periodo de actividad del restaurante -> NaN
    f = fechas.values[:, None]
    ap = series.fecha_apertura.values[None, :]
    ci = series.fecha_cierre.values[None, :]
    fuera = (~pd.isna(ap) & (f < ap)) | (~pd.isna(ci) & (f > ci))
    Vv, Kv = V.values.astype(float), K.values.astype(float)
    # Un día sin fila es un día sin ventas (cierre, canal sin servicio o dato que falta): se queda en NaN.
    # Antes se rellenaba con 0 entre el primer y el último dato, y cada hueco acababa siendo una falsa caída.
    Vv[fuera], Kv[fuera] = np.nan, np.nan

    # Alta y baja de cada canal: primer y último día con ventas de esa serie
    dato = ~np.isnan(Vv)
    hay = dato.any(0)
    primero = np.where(hay, dato.argmax(0), 0)
    ultimo = np.where(hay, len(fechas) - 1 - dato[::-1].argmax(0), 0)
    series["alta_canal"] = np.where(hay, fechas.values[primero], np.datetime64("NaT"))
    series["baja_canal"] = np.where(hay, fechas.values[ultimo], np.datetime64("NaT"))
    # Qué series se pueden entregar: la serie TOTAL es interna (la entrega solo admite canales reales)
    canales = datos.get("canales_entrega") or []
    series["entrega"] = (series.canal != TOTAL) & (series.canal.isin(canales) if canales else True)

    if datos.get("calendario_por") == "provincia" and "provincia" in cal.columns:
        flags, calendario = _calendario_por_provincia(cal, series, fechas, datos.get("calendario_columnas") or [])
        return Panel(fechas=fechas, series=series, V=Vv, K=Kv, flags=flags, nombres={}, calendario=calendario)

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


def _calendario_por_provincia(cal: pd.DataFrame, series: pd.DataFrame, fechas: pd.DatetimeIndex,
                              conservar: list[str]) -> tuple[dict, dict]:
    """Cruza el calendario por fecha + provincia. Los locales sin provincia (o con una que no está en el calendario)
    usan el calendario nacional de respaldo y quedan marcados en `series.calendario_respaldo`."""
    columnas = list(dict.fromkeys(FLAGS + [c for c in conservar if c in cal.columns]))
    nac = calendario_nacional(cal, columnas)
    nac["provincia"] = NACIONAL
    todo = pd.concat([cal[["fecha", "provincia"] + columnas], nac[["fecha", "provincia"] + columnas]], ignore_index=True)
    provincias = set(cal.provincia)
    prov = series.provincia.where(series.provincia.isin(provincias), NACIONAL)
    series["calendario_respaldo"] = (prov == NACIONAL).values
    flags, calendario = {}, {}
    for c in columnas:
        piv = todo.pivot(index="fecha", columns="provincia", values=c).reindex(fechas)
        M = piv.reindex(columns=prov.values).to_numpy()
        if c in FLAGS:
            flags[c] = np.nan_to_num(M.astype(float), nan=0.0)
        else:
            calendario[c] = M
    return flags, calendario
