"""Lo que lee la app (`vigia servir` y su API), sacado del mismo motor que la entrega.

`vigia detectar` llama a `guardar` justo después de escribir `anomalias.csv`: las alertas de la app son esas mismas
filas, con su prioridad, y las series llevan lo habitual y la variabilidad con las que se han detectado. Así Hoy,
Alertas y La red cuentan lo mismo: lo que se ve es lo que se entrega.

Es un análisis retrospectivo, como la entrega: lo habitual solo mira las semanas anteriores, pero la variabilidad
de cada serie y el XGBoost usan todo el periodo. La simulación día a día (`vigia hoy`) ya no alimenta la app: se
queda para el backtesting, en `outputs/simulacion/`.

Las tablas tienen la forma que espera `api.DatosAPI` (la misma que dejaba la simulación):
  · alertas       una por fila de anomalias.csv, con la forma de `contrato.ALERTA`
  · series        cada día con ventas de cada restaurante y canal: real, lo habitual, su variabilidad y si se evalúa
  · restaurantes  el maestro
  · dias          cuántos restaurantes se revisan cada día
  · avisos_red    los días compartidos por la red
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import contrato, prioritize, simulacion

CANALES = {"sala": "Sala", "domicilio": "Domicilio", "autoking": "Autoking"}
METRICAS = {"ventas": "ventas", "tickets": "tickets", "ventas_y_tickets": "ambas", "ambas": "ambas"}
# Por qué no se evalúa un día, en el orden en que se comprueba (los nombres son los de reto.dias_explicados)
MOTIVOS = (("festivo", "Festivo"), ("vispera_festivo", "Víspera de festivo"), ("fecha_especial", "Fecha especial"),
           ("fecha_fija", "Fecha especial del calendario"), ("apertura", "Apertura reciente"),
           ("cierre", "Cierre próximo"), ("reforma", "Cierre largo o reforma"), ("canal_pequeno", "Canal pequeño"))
COMPARTIDO = "Día compartido por la red"
SIN_REFERENCIA = "Histórico insuficiente"


def _comunidades(D) -> np.ndarray:
    """El nombre de la comunidad de cada serie tal como lo escribe el aviso de red (reto._avisos_red)."""
    com = D.restaurantes.set_index("restaurante_id").comunidad_autonoma.reindex(D.series.restaurante_id.values)
    return np.array([str(c).replace("-", " ").title() for c in com.fillna("?").values])


def _compartidos(res) -> np.ndarray:
    """(T, S) True en los días y series de un aviso de red: ahí la detección no alerta por local."""
    D = res.D
    marca = np.zeros((D.T, D.S), bool)
    if res.avisos_red is None or res.avisos_red.empty:
        return marca
    indice = {f: t for t, f in enumerate(D.fechas.strftime("%Y-%m-%d"))}
    com = _comunidades(D)
    for f, ambito in res.avisos_red[["fecha", "ambito"]].itertuples(index=False):
        if f in indice:
            marca[indice[f], slice(None) if ambito == "España" else com == ambito] = True
    return marca


def _escala(Y: np.ndarray, E: np.ndarray, Z: np.ndarray) -> np.ndarray:
    """Variabilidad (en logaritmo) con la que se midió cada día: z = log(real / habitual) / escala.

    Donde no se puede despejar (real igual a lo habitual o sin datos) se usa la mediana de la serie."""
    with np.errstate(all="ignore"):
        s = np.log(Y / E) / Z
    s[~np.isfinite(s) | (s <= 0)] = np.nan
    columnas = np.isfinite(s).any(axis=0)
    serie = np.full(s.shape[1], np.nan)
    serie[columnas] = np.nanmedian(s[:, columnas], axis=0)
    return np.where(np.isnan(s), serie[None, :], s)


def _series(res) -> pd.DataFrame:
    D = res.D
    hay = np.isfinite(D.V)
    con_referencia = np.isfinite(res.esperado_v) & np.isfinite(res.esperado_k) & (res.esperado_v > 0) \
        & (res.esperado_k > 0)
    compartido = _compartidos(res)
    motivo = np.full((D.T, D.S), None, dtype=object)
    for clave, texto in reversed(MOTIVOS):               # el primero de la lista es el que queda
        if clave in res.motivos:
            motivo[res.motivos[clave]] = texto
    motivo[(motivo == None) & compartido] = COMPARTIDO  # noqa: E711 (comparación elemento a elemento)
    motivo[(motivo == None) & ~con_referencia] = SIN_REFERENCIA  # noqa: E711
    evaluable = hay & ~res.explicado & ~compartido & con_referencia
    t, j = np.nonzero(hay)
    esp_v = np.where(con_referencia, res.esperado_v, np.nan)
    esp_k = np.where(con_referencia, res.esperado_k, np.nan)
    return pd.DataFrame({
        "fecha": D.fechas.strftime("%Y-%m-%d").to_numpy()[t],
        "restaurante_id": D.series.restaurante_id.to_numpy()[j], "canal": D.series.canal.to_numpy()[j],
        "ventas": D.V[t, j], "ventas_esperadas": esp_v[t, j],
        "ventas_escala": np.where(con_referencia, _escala(D.V, res.esperado_v, res.zv), np.nan)[t, j],
        "tickets": D.K[t, j], "tickets_esperados": esp_k[t, j],
        "tickets_escala": np.where(con_referencia, _escala(D.K, res.esperado_k, res.zk), np.nan)[t, j],
        "evaluable": evaluable[t, j],
        "motivo_exclusion": np.where(evaluable[t, j], None, motivo[t, j]),
    })


def _dias(D) -> pd.DataFrame:
    hay = np.isfinite(D.V)
    locales = D.series.restaurante_id.to_numpy()
    orden = np.argsort(locales, kind="stable")
    _, inicio = np.unique(locales[orden], return_index=True)
    return pd.DataFrame({"fecha": D.fechas.strftime("%Y-%m-%d"), "filas": hay.sum(axis=1),
                         "restaurantes_revisados": np.maximum.reduceat(hay[:, orden], inicio, axis=1).sum(axis=1)})


def _restaurantes(D) -> pd.DataFrame:
    maestro = D.series.drop_duplicates("restaurante_id").rename(columns={"zona": "comunidad"})
    maestro = maestro.reindex(columns=["restaurante_id", "marca", "comunidad", "provincia", "tipologia", "tamano",
                                       "ubicacion"])
    maestro = maestro.replace("N/D", None).astype(object)
    return maestro.where(maestro.notna(), None).reset_index(drop=True)


def _avisos(res) -> pd.DataFrame:
    columnas = ["fecha", "ambito", "canal", "tipo", "restaurantes", "texto"]
    a = res.avisos_red
    if a is None or a.empty:
        return pd.DataFrame(columns=columnas)
    return pd.DataFrame({"fecha": a.fecha, "ambito": a.ambito, "canal": None,
                         "tipo": np.where(a.sentido == "caen", "caida", "subida"),
                         "restaurantes": a.locales.astype(int), "texto": a.aviso})[columnas]


def _texto(v) -> str | None:
    return None if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == "" else str(v)


def _alertas(a: pd.DataFrame, cfg) -> pd.DataFrame:
    """Las filas de anomalias.csv con la forma de la alerta del contrato y su prioridad de negocio."""
    if a is None or a.empty:
        return pd.DataFrame(columns=list(contrato.ALERTA))
    d = a.copy()
    d["metrica"] = d.metrica.map(METRICAS).fillna("ventas")
    d["tickets"] = d.tickets.round().astype(int)
    d = prioritize.priorizar_diarias(d, cfg)
    d["dia"] = pd.to_datetime(d.fecha)
    d = d.sort_values(["restaurante_id", "canal", "tipo", "dia"])
    salto = d.groupby(["restaurante_id", "canal", "tipo"], sort=False).dia.diff().dt.days
    d["estado"] = np.select([salto.eq(1), salto.le(cfg.priorizacion.urgencia_ventana_dias)],
                            ["continua", "repetida"], default="nueva")
    canales = d.groupby(["restaurante_id", "fecha"]).canal.agg(lambda c: sorted(set(c)))
    pesos = cfg.priorizacion
    w = np.array([pesos.peso_impacto, pesos.peso_severidad, pesos.peso_persistencia])
    w = 100 * w / (w.sum() or 1)
    registros = []
    for r in d.itertuples(index=False):
        # Con «ambas», el contrato pide la desviación de ventas; si no, la de la métrica que manda (la de la entrega)
        pct = round((r.ventas / r.ventas_esperadas - 1) * 100, 2) if r.metrica == "ambas" else float(r.desviacion_pct)
        breve = _texto(getattr(r, "explicacion", None))
        larga = _texto(getattr(r, "detalle", None)) or breve
        registros.append({
            "alerta_id": contrato.alerta_id(r.restaurante_id, r.canal, r.fecha),
            "restaurante_id": r.restaurante_id, "canal": r.canal, "fecha": r.fecha, "tipo": r.tipo,
            "score": round(float(r.score), 4), "metrica": r.metrica,
            "ventas": round(float(r.ventas), 2), "ventas_esperadas": round(float(r.ventas_esperadas), 2),
            "tickets": int(r.tickets), "tickets_esperados": round(float(r.tickets_esperados), 2),
            "desviacion_pct": pct, "impacto_eur": round(float(r.impacto_eur), 2),
            "prioridad": r.prioridad.lower(), "prioridad_puntos": float(r.prioridad_puntos),
            "urgencia": r.urgencia.lower(), "confianza": "alta" if r.comp_rareza >= 1 else "media",
            "estado": r.estado,
            "motivos": [{"regla": "calendario", "descartado": True, "texto": "Sin festivo, víspera ni fecha especial."},
                        {"regla": "compartido", "descartado": True, "texto": "Sin aviso de red para ese día."}],
            "explicacion": larga or "", "explicacion_corta": breve or "",
            "recomendacion": _texto(getattr(r, "recomendacion", None)) or "",
            "desglose_prioridad": dict(zip(("impacto", "rareza", "urgencia"),
                                           [round(float(x), 1) for x in w * [r.comp_impacto, r.comp_rareza,
                                                                              r.comp_urgencia]])),
            "canales_afectados": [c for c in canales[r.restaurante_id, r.fecha] if c != r.canal],
            "dias_seguidos": int(r.racha_dias),
            "contexto": _texto(getattr(r, "contexto", None)),
        })
    return pd.DataFrame(registros).sort_values(["fecha", "prioridad_puntos", "alerta_id"],
                                              ascending=[True, False, True], ignore_index=True)


def tablas(res, a: pd.DataFrame, cfg=None) -> dict[str, pd.DataFrame]:
    """Las cinco tablas de la app a partir del resultado de la detección y de las alertas entregadas."""
    cfg = cfg if cfg is not None else res.D.cfg
    return {"alertas": _alertas(a, cfg), "series": _series(res), "restaurantes": _restaurantes(res.D),
            "dias": _dias(res.D), "avisos_red": _avisos(res)}


COLUMNAS_CAMBIO = ["tipo_alerta", "ambito", "lugar", "restaurante_id", "canal", "comunidad", "provincia", "direccion",
                   "fecha_inicio", "fecha_aviso", "fecha_fin", "dias", "estado", "desviacion_pct", "impacto_eur", "locales",
                   "en_zona"]


def cambios(tipos: pd.DataFrame | None) -> pd.DataFrame:
    """Los cambios de nivel, de tendencia y los movimientos de zona de tipos_alerta.csv, para el asistente.

    Los días atípicos no van: son las alertas. `lugar` es el nombre para leer: la comunidad en una zona y la provincia
    en un local."""
    from .reto_web import _nombre_prov

    if tipos is None or tipos.empty:
        return pd.DataFrame(columns=COLUMNAS_CAMBIO)
    c = tipos[tipos.tipo_alerta != "dia_atipico"].copy()
    c["lugar"] = [_nombre_prov(com if amb != "local" else pro)
                  for amb, com, pro in zip(c.ambito, c.comunidad, c.provincia)]
    c = c.reindex(columns=COLUMNAS_CAMBIO).astype(object)
    c = c.where(c.notna(), None)
    for k in ("dias", "locales"):
        c[k] = c[k].astype(int)
    for k in ("desviacion_pct", "impacto_eur"):
        c[k] = [None if v is None else round(float(v), 2) for v in c[k]]
    c["en_zona"] = c.en_zona.astype(bool)
    return c.reset_index(drop=True)


def guardar(res, a: pd.DataFrame, salida: Path, cfg=None, tipos: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """Escribe las tablas en `salida` (outputs/rbe), donde las lee `vigia servir`. Con `tipos` (tipos_alerta.csv),
    también los cambios y zonas para el asistente (cambios.parquet)."""
    salida = Path(salida)
    t = tablas(res, a, cfg)
    simulacion.guardar(t, salida, {"version": 2, "motor": "vigia detectar", "alertas": len(t["alertas"])})
    ruta = salida / "cambios.parquet"
    if tipos is None:
        ruta.unlink(missing_ok=True)                       # nada viejo que no corresponda a esta detección
    else:
        t["cambios"] = cambios(tipos)
        temporal = salida / "cambios.parquet.tmp"
        t["cambios"].to_parquet(temporal, index=False, engine="pyarrow")
        temporal.replace(ruta)
    return t
