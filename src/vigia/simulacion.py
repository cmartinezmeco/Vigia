"""Simulación del cierre diario, solo con el pasado de cada día, para el backtesting (`vigia hoy`).

Ya no alimenta la app: la app lee lo que deja `vigia detectar` (salida_app.py), el mismo motor que la entrega. Por
eso escribe en outputs/simulacion/ y no en outputs/rbe/."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from . import baseline, contrato, explicados, explain, prioritize, reto
from .config import RAIZ, Cfg, cargar_config
from .io import Panel, cargar_datos, construir_panel

FICHEROS = ("alertas", "series", "restaurantes", "dias", "avisos_red")
MANIFIESTO = "simulacion.json"
CANALES = {"sala": "Sala", "domicilio": "Domicilio", "autoking": "Autoking"}


def _entregables(panel: Panel) -> Panel:
    cols = panel.series.canal.isin(contrato.CANALES).to_numpy()
    if not cols.any():
        raise ValueError("Los datos no contienen los canales sala, domicilio o autoking.")
    return replace(panel, series=panel.series.loc[cols].reset_index(drop=True),
                   V=panel.V[:, cols], K=panel.K[:, cols],
                   flags={k: v[:, cols] for k, v in panel.flags.items()},
                   calendario={k: v[:, cols] for k, v in panel.calendario.items()})


def _alertas(panel: Panel, cfg: Cfg, v: baseline.Ajuste, k: baseline.Ajuste,
             ex: explicados.Explicados) -> pd.DataFrame:
    regla = cfg.get("reto", {})
    with np.errstate(divide="ignore", invalid="ignore"):
        rv, rk = panel.V / v.esp_rapido - 1, panel.K / k.esp_rapido - 1
    banda = float(regla.get("banda_log", reto.BANDA_LOG))
    umbral = float(regla.get("umbral_z", reto.UMBRAL_Z))
    bajo, alto = np.expm1([-banda, banda])
    cv = np.isfinite(v.z_rapido) & (np.abs(v.z_rapido) > umbral) & ((rv < bajo) | (rv > alto))
    ck = np.isfinite(k.z_rapido) & (np.abs(k.z_rapido) > umbral) & ((rk < bajo) | (rk > alto))
    ambas = cv & ck & (np.sign(rv) == np.sign(rk))
    tickets = ck & (~cv | (np.abs(k.z_rapido) > np.abs(v.z_rapido)))
    referencias = np.isfinite(v.esp_rapido) & np.isfinite(k.esp_rapido) & np.isfinite(panel.K)
    t, j = np.nonzero(ex.evaluable & (cv | ck) & referencias)
    dos, ticket = ambas[t, j], tickets[t, j]
    pct = np.where(dos | ~ticket, rv[t, j], rk[t, j])
    d = pd.DataFrame({
        "restaurante_id": panel.series.restaurante_id.to_numpy()[j], "canal": panel.series.canal.to_numpy()[j],
        "fecha": panel.fechas[t].strftime("%Y-%m-%d"), "tipo": np.where(pct < 0, "caida", "subida"),
        "score": np.abs(np.where(ticket, k.z_rapido[t, j], v.z_rapido[t, j])).round(3),
        "metrica": np.where(dos, "ambas", np.where(ticket, "tickets", "ventas")),
        "ventas": panel.V[t, j].round(2), "ventas_esperadas": v.esp_rapido[t, j].round(2),
        "tickets": panel.K[t, j].astype(int), "tickets_esperados": k.esp_rapido[t, j].round(2),
        "desviacion_pct": (100 * pct).round(2), "z_ventas": v.z_rapido[t, j], "z_tickets": k.z_rapido[t, j],
    })
    if d.empty:
        return pd.DataFrame(columns=list(contrato.ALERTA))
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
    for a in d.itertuples(index=False):
        metrica = {"ventas": "ventas", "tickets": "tickets", "ambas": "ventas y tickets"}[a.metrica]
        corta = f"{CANALES[a.canal]} registra un {abs(a.desviacion_pct):.1f} % {'menos' if a.tipo == 'caida' else 'más'} en {metrica}."
        larga = (f"{corta} Se compara con días equivalentes anteriores y con los locales del mismo canal. "
                 "El calendario y los avisos de red no explican esta desviación.")
        cambio_tickets = abs(a.tickets / a.tickets_esperados - 1)
        cambio_medio = abs((a.ventas / max(a.tickets, 1)) / (a.ventas_esperadas / a.tickets_esperados) - 1)
        recomendacion = explain.recomendar({
            "tipo_alerta": "puntual", "direccion": "caída" if a.tipo == "caida" else "subida",
            "canal": CANALES[a.canal], "real_eur": a.ventas, "esperado_eur": a.ventas_esperadas,
            "palanca": "tickets" if cambio_tickets >= cambio_medio else "ticket_medio",
        })
        fila = {c: getattr(a, c) for c in ("restaurante_id", "canal", "fecha", "tipo", "score", "metrica",
                "ventas", "ventas_esperadas", "tickets", "tickets_esperados", "desviacion_pct", "prioridad_puntos", "estado")}
        fila.update(alerta_id=contrato.alerta_id(a.restaurante_id, a.canal, a.fecha),
                    impacto_eur=round(a.impacto_eur, 2), prioridad=a.prioridad.lower(), urgencia=a.urgencia.lower(),
                    confianza="alta" if a.comp_rareza >= 1 else "media",
                    motivos=[{"regla": "calendario", "descartado": True, "texto": "Sin festivo, víspera ni fecha especial."},
                             {"regla": "compartido", "descartado": True, "texto": "Sin aviso de red para ese canal."}],
                    explicacion=larga, explicacion_corta=corta, recomendacion=recomendacion,
                    desglose_prioridad=dict(zip(("impacto", "rareza", "urgencia"),
                        [round(float(x), 1) for x in w * [a.comp_impacto, a.comp_rareza, a.comp_urgencia]])),
                    canales_afectados=[c for c in canales[a.restaurante_id, a.fecha] if c != a.canal],
                    dias_seguidos=a.racha_dias)
        registros.append(fila)
    return pd.DataFrame(registros).sort_values(["fecha", "prioridad_puntos", "alerta_id"],
                                              ascending=[True, False, True], ignore_index=True)


def calcular(panel: Panel, cfg: Cfg) -> dict[str, pd.DataFrame]:
    """Precalcula de una pasada. El día D se evalúa con referencias ajustadas hasta D−1."""
    panel = _entregables(panel)
    # Incluso si se llama con el perfil por defecto, el simulador exige el patrón causal.
    diario = Cfg({**cfg, "baseline": {**cfg.baseline, "diario": True}})
    corte = diario.get("simulacion", {}).get("fecha_corte_calendario")
    v = baseline.ajustar_metrica(panel.V, panel, diario, corte)
    k = baseline.ajustar_metrica(panel.K, panel, diario, corte)
    ex = explicados.marcar_con_patron(panel, diario, v, k, solo_observado=True)
    alertas = _alertas(panel, diario, v, k, ex)
    fechas = panel.fechas.strftime("%Y-%m-%d").to_numpy()
    locales = panel.series.restaurante_id.to_numpy()
    canales = panel.series.canal.to_numpy()
    hay = np.isfinite(panel.V)
    orden = np.argsort(locales)
    _, inicio = np.unique(locales[orden], return_index=True)
    dias = pd.DataFrame({"fecha": fechas, "filas": hay.sum(axis=1),
                         "restaurantes_revisados": np.maximum.reduceat(hay[:, orden], inicio, axis=1).sum(axis=1)})
    t, j = np.nonzero(hay)
    con_referencia = np.isfinite(v.esp_rapido[t, j]) & np.isfinite(k.esp_rapido[t, j])
    observaciones = pd.DataFrame({
        "fecha": fechas[t], "restaurante_id": locales[j], "canal": canales[j],
        "ventas": panel.V[t, j], "ventas_esperadas": v.esp_rapido[t, j], "ventas_escala": v.s_rapido[t, j],
        "tickets": panel.K[t, j], "tickets_esperados": k.esp_rapido[t, j], "tickets_escala": k.s_rapido[t, j],
        "evaluable": ex.evaluable[t, j] & con_referencia,
        "motivo_exclusion": np.where(ex.motivo[t, j] != "", ex.motivo[t, j],
                                     np.where(con_referencia, None, "Histórico insuficiente")),
    })
    maestro = panel.series.drop_duplicates("restaurante_id").rename(columns={"zona": "comunidad"})
    maestro = maestro.reindex(columns=["restaurante_id", "marca", "comunidad", "provincia", "tipologia", "tamano", "ubicacion"])
    maestro = maestro.replace("N/D", None)
    avisos = pd.DataFrame(ex.avisos_red, columns=["fecha", "ambito", "canal", "tipo", "restaurantes", "texto"])
    return {"alertas": alertas, "series": observaciones, "restaurantes": maestro, "dias": dias, "avisos_red": avisos}


def guardar(tablas: dict[str, pd.DataFrame], salida: Path, origen: dict) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=salida) as temporal:
        tmp = Path(temporal)
        for nombre in FICHEROS:
            tabla = tablas[nombre]
            if "fecha" in tabla:
                tabla = tabla.assign(fecha=tabla.fecha.astype("string"))
            tabla.to_parquet(tmp / f"{nombre}.parquet", index=False, engine="pyarrow")
        (tmp / MANIFIESTO).write_text(json.dumps(origen, ensure_ascii=False), encoding="utf-8")
        (salida / MANIFIESTO).unlink(missing_ok=True)
        for nombre in FICHEROS:
            (tmp / f"{nombre}.parquet").replace(salida / f"{nombre}.parquet")
        (tmp / MANIFIESTO).replace(salida / MANIFIESTO)


def leer_dia(salida: Path, fecha: str | None = None, cfg: Cfg | None = None) -> dict:
    """Lee únicamente las alertas y avisos de la fecha solicitada, sin reentrenar."""
    from pyarrow import parquet

    dias = parquet.read_table(salida / "dias.parquet").to_pylist()
    ultima, primera = dias[-1]["fecha"], dias[0]["fecha"]
    fecha = fecha or ultima
    if not primera <= fecha <= ultima:
        raise ValueError(f"La fecha simulada debe estar entre {primera} y {ultima}.")
    cuentan = next(d for d in dias if d["fecha"] == fecha)

    def registros(tabla: str) -> list[dict]:
        return parquet.read_table(salida / f"{tabla}.parquet", filters=[("fecha", "=", fecha)]).to_pylist()

    alertas = registros("alertas")
    avisos = registros("avisos_red")
    for aviso in avisos:
        aviso.pop("fecha")
    return {"dia_simulado": fecha, "resumen": {
        "alertas": len(alertas), "alertas_altas": sum(a["prioridad"] == "alta" for a in alertas),
        "eur_por_debajo": round(sum(min(0, a["impacto_eur"]) for a in alertas), 2),
        "eur_por_encima": round(sum(max(0, a["impacto_eur"]) for a in alertas), 2),
        "restaurantes_revisados": cuentan["restaurantes_revisados"],
        "restaurantes_con_alerta": len({a["restaurante_id"] for a in alertas}),
    }, "alertas": alertas, "avisos_red": avisos, "grupos": _grupos(salida, fecha, cfg)}


def _grupos(salida: Path, fecha: str, cfg: Cfg | None) -> list[dict]:
    """Patrones en varios locales del día con las alertas de la ventana y los locales activos (grupos.py)."""
    from datetime import date, timedelta

    from pyarrow import parquet

    from . import grupos

    cfg = cfg if cfg is not None else cargar_config()
    desde = (date.fromisoformat(fecha) - timedelta(days=int(cfg.get("grupos", {}).get("ventana_dias", 2)))).isoformat()
    alertas = parquet.read_table(salida / "alertas.parquet", filters=[("fecha", ">=", desde), ("fecha", "<=", fecha)],
                                 columns=["restaurante_id", "canal", "fecha", "tipo", "metrica", "impacto_eur",
                                          "desviacion_pct", "alerta_id"]).to_pandas()
    activos = parquet.read_table(salida / "series.parquet", filters=[("fecha", "=", fecha)],
                                 columns=["restaurante_id", "canal", "ventas"]).to_pandas()
    activos = activos[activos.ventas.notna()]
    maestro = parquet.read_table(salida / "restaurantes.parquet").to_pandas()
    return grupos.agrupar(alertas, maestro, activos, fecha, cfg)


def _origen(cfg: Cfg) -> dict:
    carpeta = RAIZ / cfg.datos.dir
    nombres = cfg.datos.get("ficheros", {})
    archivos = []
    for tabla in ("ventas", "calendario", "restaurantes"):
        base = nombres.get(tabla, tabla)
        for ruta in (carpeta / base, carpeta / f"{base}.csv", carpeta / f"{base}.parquet"):
            if ruta.is_file():
                st = ruta.stat()
                archivos.append([str(ruta.resolve()), st.st_size, st.st_mtime_ns])
    configuracion = {k: cfg.get(k) for k in ("datos", "baseline", "explicados", "priorizacion", "reto", "simulacion")}
    return {"version": 1, "archivos": archivos, "configuracion": json.dumps(configuracion, sort_keys=True, default=str)}


def argumentos(parser) -> None:
    parser.add_argument("--datos", help="Carpeta con los CSV de RBE; por defecto se usa config/rbe.yaml")
    parser.add_argument("--salida", default="outputs/simulacion", help="Directorio de las salidas locales")
    parser.add_argument("--recalcular", action="store_true", help="Reconstruye el histórico aunque exista")
    parser.add_argument("--json", action="store_true", help="Escribe el día simulado en el formato del contrato")


def comando(cfg: Cfg, args) -> int:
    ruta = args.config or RAIZ / "config" / "rbe.yaml"
    cfg = cargar_config(ruta, **({"datos": {"dir": args.datos}} if args.datos else {}))
    salida = RAIZ / args.salida
    origen = _origen(cfg)
    marca = salida / MANIFIESTO
    try:
        vigente = marca.is_file() and json.loads(marca.read_text(encoding="utf-8")) == origen
    except ValueError:
        vigente = False
    try:
        if args.recalcular or not vigente or not all((salida / f"{n}.parquet").is_file() for n in FICHEROS):
            guardar(calcular(construir_panel(cargar_datos(cfg)), cfg), salida, origen)
        dia = leer_dia(salida, args.fecha, cfg)
    except (FileNotFoundError, ImportError, ValueError) as exc:
        import sys

        print(f"No se pudo simular el día: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(dia, ensure_ascii=False))
    else:
        r = dia["resumen"]
        print(f"Vigía · simulación con datos hasta el {dia['dia_simulado']}")
        print(f"{r['restaurantes_revisados']} restaurantes revisados · {r['alertas']} alertas · "
              f"{r['alertas_altas']} de prioridad alta · {len(dia['avisos_red'])} avisos de red · "
              f"{len(dia['grupos'])} patrones en varios locales")
    return 0
