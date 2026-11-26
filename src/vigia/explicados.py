"""Días con explicación y días compartidos: qué días **no** pueden ser una anomalía según el enunciado.

Para cada restaurante, canal y día dice si se evalúa y, si no, por qué (en lenguaje de negocio, para la web y la
explicación). Las reglas, por orden:

1. Sin fila: un día sin ventas nunca se evalúa.
2. Fuera del periodo evaluado (del 05/08/2023 al 30/09/2026 con los datos del reto).
3. Calendario de la provincia: `tipo_festivo` con valor, `vispera_festivo = 1`, `fecha_especial` con valor, y las
   fechas fijas 24, 25 y 31 de diciembre y 1, 5 y 6 de enero. **No** se usa `tipo_dia`: su «vispera» incluye los
   viernes y su «festivo», los sábados.
4. Las 8 semanas tras la apertura del restaurante o el alta del canal.
5. Las 4 semanas antes del cierre del restaurante o la baja del canal.
6. Los 7 días antes y después de un cierre del restaurante de 7 días o más (una reforma).
7. Día compartido: muchos restaurantes de la comunidad o de España se desvían a la vez en el mismo sentido.
   El enunciado los trata como neutros: ni suman ni restan.
8. Canal muy pequeño: menos de 150 € o 25 tickets esperados ese día.

El perfil diario usa el patrón esperado de ventas y tickets. Los días compartidos se contrastan con las
ventas esperadas antes de descontar el movimiento de los comparables. Las llamadas sin un patrón pueden
usar la mediana del mismo día de la semana en las 4 semanas anteriores.

    python -m vigia.explicados -c config/rbe.yaml      # recuento por motivo (en local: son datos reales)
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .config import Cfg, cargar_config
from .io import TOTAL, Panel, cargar_datos, construir_panel

if TYPE_CHECKING:
    from .baseline import Ajuste

# Códigos de exclusión, por prioridad: si un día cumple varias reglas, el motivo es el de la primera
EVALUABLE, SIN_FILA, FUERA_PERIODO, CALENDARIO, APERTURA, CIERRE, REFORMA, COMPARTIDO, PEQUENO = range(9)
REGLAS = {SIN_FILA: "sin_fila", FUERA_PERIODO: "fuera_periodo", CALENDARIO: "calendario", APERTURA: "apertura",
          CIERRE: "cierre", REFORMA: "reforma", COMPARTIDO: "compartido", PEQUENO: "pequeno"}

TEXTO_FESTIVO = {"national_holidays": "Festivo nacional", "regional_holidays": "Festivo de la comunidad",
                 "local_holidays": "Festivo local en la provincia"}
TEXTO_ESPECIAL = {"noche_buena": "Nochebuena", "navidad": "Navidad", "noche_vieja": "Nochevieja",
                  "new_year": "Año Nuevo"}
TEXTO_FIJA = {(12, 24): "Nochebuena", (12, 25): "Navidad", (12, 31): "Nochevieja", (1, 1): "Año Nuevo",
              (1, 5): "Víspera de Reyes", (1, 6): "Reyes"}
DEFECTO = {"periodo_inicio": None, "periodo_fin": None,
           "fechas_fijas": ["12-24", "12-25", "12-31", "01-01", "01-05", "01-06"],
           "semanas_apertura": 8, "semanas_cierre": 4, "cierre_largo_dias": 7, "margen_cierre_dias": 7,
           "min_ventas_esperadas": 150, "min_tickets_esperados": 25,
           "compartido_desviacion": 0.30, "compartido_proporcion": 0.50, "compartido_min_restaurantes": 20}


@dataclass
class Explicados:
    """Resultado por día y serie (matrices T × S, como el panel)."""
    evaluable: np.ndarray                 # bool: se evalúa
    codigo: np.ndarray                    # int8: EVALUABLE o el código del primer motivo que aplica
    motivo: np.ndarray                    # texto del motivo ('' si se evalúa)
    compartido: np.ndarray                # bool: día neutro (muchos restaurantes a la vez)
    reglas: dict = field(default_factory=dict)    # nombre de la regla -> máscara (sin prioridad, para recuentos)
    cierres_largos: pd.DataFrame = field(default_factory=pd.DataFrame)
    avisos_red: list[dict] = field(default_factory=list)


def _params(cfg: Cfg | None) -> dict:
    return {**DEFECTO, **dict((cfg or {}).get("explicados") or {})}


def referencia_simple(X: np.ndarray, semanas: int = 4) -> np.ndarray:
    """Mediana del mismo día de la semana en las `semanas` anteriores (solo pasado; NaN si no hay ninguna)."""
    T = X.shape[0]
    pila = np.full((semanas,) + X.shape, np.nan)
    for k in range(1, semanas + 1):
        pila[k - 1, 7 * k:] = X[:T - 7 * k]
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.nanmedian(pila, axis=0)


def _ventana(fechas: pd.DatetimeIndex, inicio, dias_antes: int, dias_despues: int) -> np.ndarray:
    """Máscara T × S: días entre inicio − dias_antes e inicio + dias_despues (inicio por serie; NaT = nada)."""
    f = fechas.values[:, None]
    ini = np.asarray(inicio, dtype="datetime64[ns]")[None, :]
    ok = ~np.isnat(ini)
    a = ini - np.timedelta64(dias_antes, "D")
    b = ini + np.timedelta64(dias_despues, "D")
    return ok & (f >= a) & (f <= b)


def _cierres_largos(panel: Panel, min_dias: int) -> pd.DataFrame:
    """Huecos de `min_dias` o más sin ninguna venta del restaurante, entre su primer y su último día con ventas."""
    filas = []
    actividad = {}
    for r, idx in panel.series.groupby("restaurante_id").groups.items():
        actividad[r] = ~np.isnan(panel.V[:, list(idx)]).all(axis=1)
    for r, act in actividad.items():
        dias = np.flatnonzero(act)
        if len(dias) < 2:
            continue
        salto = np.diff(dias) - 1                     # días sin ventas entre dos días con ventas
        for k in np.flatnonzero(salto >= min_dias):
            a, b = dias[k] + 1, dias[k + 1] - 1
            filas.append({"restaurante_id": r, "desde": panel.fechas[a], "hasta": panel.fechas[b], "dias": b - a + 1})
    return pd.DataFrame(filas, columns=["restaurante_id", "desde", "hasta", "dias"])


def _calendario(panel: Panel, p: dict) -> tuple[np.ndarray, np.ndarray]:
    """Máscara y texto de los días explicados por el calendario."""
    T, S = panel.V.shape
    texto = np.full((T, S), "", dtype=object)
    cal = panel.calendario
    if cal:
        tf = np.asarray(cal.get("tipo_festivo", np.full((T, S), "")), dtype=object)
        fe = np.asarray(cal.get("fecha_especial", np.full((T, S), "")), dtype=object)
        vi = pd.to_numeric(pd.Series(np.asarray(cal.get("vispera_festivo", np.zeros((T, S)))).ravel()),
                           errors="coerce").fillna(0).to_numpy().reshape(T, S)
        vacio = lambda a: pd.isna(a) | (a == "")  # noqa: E731
        es_v = vi == 1
        texto[es_v] = "Víspera de festivo"
        for clave, t in TEXTO_FESTIVO.items():
            texto[tf == clave] = t
        otros = ~vacio(tf) & ~np.isin(tf, list(TEXTO_FESTIVO))
        texto[otros] = "Festivo"
        for clave, t in TEXTO_ESPECIAL.items():
            texto[fe == clave] = t
        otros = ~vacio(fe) & ~np.isin(fe, list(TEXTO_ESPECIAL))
        texto[otros] = "Fecha especial"
    else:  # sin calendario por provincia (datos sintéticos): el indicador de festivo del panel
        texto[panel.flags.get("festivo", np.zeros((T, S))) > 0] = "Festivo"
    fijas = {tuple(int(x) for x in s.split("-")) for s in p["fechas_fijas"]}
    for i, f in enumerate(panel.fechas):
        if (f.month, f.day) in fijas:
            texto[i, :] = TEXTO_FIJA.get((f.month, f.day), "Fecha fija de Navidad o Reyes")
    return texto != "", texto


def mascara_calendario(panel: Panel, cfg: Cfg) -> np.ndarray:
    """Días explicados por el calendario de la provincia o por una fecha fija del reto."""
    return _calendario(panel, _params(cfg))[0]


def _compartidos(panel: Panel, dev: np.ndarray, p: dict, avisos: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """Días en que una parte grande de los restaurantes de la comunidad o de España se desvía en el mismo sentido."""
    T, S = dev.shape
    marca = np.zeros((T, S), dtype=bool)
    texto = np.full((T, S), "", dtype=object)
    umbral, prop, minimo = p["compartido_desviacion"], p["compartido_proporcion"], p["compartido_min_restaurantes"]
    zona = panel.series["zona"].astype(str) if "zona" in panel.series else pd.Series(["N/D"] * S)
    grupos = [("España", np.ones(S, dtype=bool))]
    grupos += [(z, (zona == z).to_numpy()) for z in sorted(zona.unique()) if z not in ("N/D", "nan")]
    for canal in panel.series.canal.unique():
        en_canal = (panel.series.canal == canal).to_numpy()
        for nombre, en_grupo in grupos:
            cols = np.flatnonzero(en_canal & en_grupo)
            if len(cols) < minimo:
                continue
            d = dev[:, cols]
            n = (~np.isnan(d)).sum(axis=1)
            bajan = (d < -umbral).sum(axis=1)
            suben = (d > umbral).sum(axis=1)
            for cuenta, verbo in ((bajan, "caen"), (suben, "suben")):
                with np.errstate(all="ignore"):
                    frac = np.where(n >= minimo, cuenta / np.maximum(n, 1), 0.0)
                dias = np.flatnonzero(frac >= prop)
                donde = "España" if nombre == "España" else nombre.replace("-", " ").title()
                for t in dias:
                    mensaje = (f"Día compartido: el {frac[t]:.0%} de los restaurantes de {donde} "
                               f"{verbo} a la vez").replace("%", " %")
                    nuevo = ~marca[t, cols]
                    marca[t, cols] = True
                    texto[t, cols[nuevo]] = mensaje
                    avisos.append({"fecha": panel.fechas[t].date().isoformat(), "ambito": donde, "canal": canal,
                                   "tipo": "caida" if verbo == "caen" else "subida",
                                   "restaurantes": int(cuenta[t]), "texto": mensaje})
    return marca, texto


def marcar(panel: Panel, cfg: Cfg | None = None, esperado_ventas: np.ndarray | None = None,
           esperado_tickets: np.ndarray | None = None, *,
           esperado_ventas_compartido: np.ndarray | None = None, con_esperado: bool = True,
           solo_observado: bool = False) -> Explicados:
    """Aplica las reglas del enunciado sobre qué no es una anomalía a todas las series del panel.

    Con `con_esperado=False` solo aplica las reglas que no dependen de lo esperado (sin fila, periodo, calendario,
    apertura, cierre y reforma): el canal pequeño y los días compartidos quedan a cargo de quien llama.
    Con `solo_observado` se excluyen reformas a partir de la reapertura y no se anticipan cierres."""
    p = _params(cfg)
    T, S = panel.V.shape
    fechas, series = panel.fechas, panel.series
    hay_fila = ~np.isnan(panel.V)
    reglas = {}

    # Periodo evaluado
    dentro = np.ones(T, dtype=bool)
    if p["periodo_inicio"]:
        dentro &= fechas >= pd.Timestamp(p["periodo_inicio"])
    if p["periodo_fin"]:
        dentro &= fechas <= pd.Timestamp(p["periodo_fin"])
    reglas["fuera_periodo"] = np.repeat(~dentro[:, None], S, axis=1)

    # Calendario
    reglas["calendario"], txt_cal = _calendario(panel, p)

    # Apertura y alta del canal; cierre y baja del canal. Si el primer o el último día con ventas coincide con el
    # principio o el final de los datos, no es una apertura ni un cierre: el restaurante ya estaba o sigue abierto.
    d_ap, d_ci = 7 * p["semanas_apertura"] - 1, 7 * p["semanas_cierre"] - 1
    primero, ultimo = fechas[0], fechas[-1]

    def real(col, borde, antes):
        if col not in series:
            return np.full(S, np.datetime64("NaT"), dtype="datetime64[ns]")
        v = pd.to_datetime(series[col]).to_numpy(dtype="datetime64[ns]")
        return np.where((v > np.datetime64(borde)) if antes else (v < np.datetime64(borde)), v, np.datetime64("NaT"))

    ap_r, alta = real("fecha_apertura", primero, True), real("alta_canal", primero, True)
    m_ap_r, m_alta = _ventana(fechas, ap_r, 0, d_ap), _ventana(fechas, alta, 0, d_ap)
    if solo_observado:
        # El maestro describe la última venta observada retrospectivamente, no un cierre anunciado.
        m_ci_r = m_baja = np.zeros((T, S), dtype=bool)
    else:
        ci_r, baja = real("fecha_cierre", ultimo, False), real("baja_canal", ultimo, False)
        m_ci_r, m_baja = _ventana(fechas, ci_r, d_ci, 0), _ventana(fechas, baja, d_ci, 0)
    reglas["apertura"], reglas["cierre"] = m_ap_r | m_alta, m_ci_r | m_baja

    # Cierres de 7 días o más: 7 días antes y después
    cierres = _cierres_largos(panel, p["cierre_largo_dias"])
    reforma = np.zeros((T, S), dtype=bool)
    txt_ref = np.full((T, S), "", dtype=object)
    margen = np.timedelta64(p["margen_cierre_dias"], "D")
    f = fechas.values
    for c in cierres.itertuples(index=False):
        cols = np.flatnonzero((series.restaurante_id == c.restaurante_id).to_numpy())
        filas = (f > np.datetime64(c.hasta)) & (f <= np.datetime64(c.hasta) + margen)
        if not solo_observado:
            filas |= (f >= np.datetime64(c.desde) - margen) & (f < np.datetime64(c.desde))
        reforma[np.ix_(filas, cols)] = True
        txt_ref[np.ix_(filas, cols)] = f"Junto a un cierre del restaurante de {c.dias} días (posible reforma)"
    reglas["reforma"] = reforma

    avisos = []
    if con_esperado:
        # Lo esperado: el patrón que se pase o, si no, la referencia sencilla
        ev = esperado_ventas if esperado_ventas is not None else referencia_simple(panel.V)
        ek = esperado_tickets if esperado_tickets is not None else referencia_simple(panel.K)
        ev_compartido = ev if esperado_ventas_compartido is None else esperado_ventas_compartido
        with np.errstate(all="ignore"):
            dev = np.where(ev_compartido > 0, panel.V / ev_compartido - 1, np.nan)
        reglas["compartido"], txt_comp = _compartidos(panel, dev, p, avisos)
        with np.errstate(invalid="ignore"):
            reglas["pequeno"] = (ev < p["min_ventas_esperadas"]) | (ek < p["min_tickets_esperados"])
    else:
        # Quien llama calcula lo esperado, el canal pequeño y los días compartidos por su cuenta (el detector)
        reglas["compartido"] = reglas["pequeno"] = np.zeros((T, S), dtype=bool)
        txt_comp = ""
    reglas["sin_fila"] = ~hay_fila

    textos = {
        "sin_fila": "Sin ventas ese día", "fuera_periodo": "Fuera del periodo evaluado", "calendario": txt_cal,
        "apertura": np.where(m_ap_r, f"Primeras {p['semanas_apertura']} semanas tras la apertura del restaurante",
                             f"Primeras {p['semanas_apertura']} semanas del canal"),
        "cierre": np.where(m_ci_r, f"Últimas {p['semanas_cierre']} semanas antes del cierre del restaurante",
                           f"Últimas {p['semanas_cierre']} semanas antes de la baja del canal"),
        "reforma": txt_ref, "compartido": txt_comp,
        "pequeno": f"Canal muy pequeño ese día: menos de {p['min_ventas_esperadas']} € o "
                   f"{p['min_tickets_esperados']} tickets esperados",
    }
    codigo = np.full((T, S), EVALUABLE, dtype=np.int8)
    motivo = np.full((T, S), "", dtype=object)
    for cod in sorted(REGLAS, reverse=True):               # la regla de más prioridad escribe la última
        nombre = REGLAS[cod]
        m = reglas[nombre]
        codigo[m] = cod
        t = textos[nombre]
        motivo[m] = t[m] if isinstance(t, np.ndarray) else t
    return Explicados(evaluable=codigo == EVALUABLE, codigo=codigo, motivo=motivo,
                      compartido=reglas["compartido"] & hay_fila, reglas=reglas, cierres_largos=cierres, avisos_red=avisos)


def marcar_con_patron(panel: Panel, cfg: Cfg, ventas: Ajuste, tickets: Ajuste, *,
                     solo_observado: bool = False) -> Explicados:
    """Aplica las exclusiones usando ambos ajustes del patrón diario."""
    ventas_sin_comparables = ventas.esp_rapido * np.exp(-ventas.m_rapido)
    return marcar(panel, cfg, ventas.esp_rapido, tickets.esp_rapido,
                  esperado_ventas_compartido=ventas_sin_comparables, solo_observado=solo_observado)


def tabla(panel: Panel, ex: Explicados, solo_entrega: bool = True) -> pd.DataFrame:
    """Una fila por día con ventas: restaurante_id, canal, fecha, evaluable, motivo_exclusion."""
    s = panel.series
    cols = np.flatnonzero(s.entrega.to_numpy()) if (solo_entrega and "entrega" in s) else \
        np.flatnonzero((s.canal != TOTAL).to_numpy())
    t_idx, c_idx = np.nonzero(~np.isnan(panel.V[:, cols]))
    j = cols[c_idx]
    return pd.DataFrame({"restaurante_id": s.restaurante_id.to_numpy()[j], "canal": s.canal.to_numpy()[j],
                         "fecha": panel.fechas[t_idx], "evaluable": ex.evaluable[t_idx, j],
                         "compartido": ex.compartido[t_idx, j], "motivo_exclusion": ex.motivo[t_idx, j]})


def recuento(panel: Panel, ex: Explicados) -> pd.DataFrame:
    """Filas con ventas por regla: cuántas cumple cada una (sin prioridad) y cuántas tienen ese motivo (con)."""
    s = panel.series
    cols = np.flatnonzero(s.entrega.to_numpy()) if "entrega" in s else np.flatnonzero((s.canal != TOTAL).to_numpy())
    fila = ~np.isnan(panel.V[:, cols])
    filas = [{"regla": "evaluable", "cumplen": int((ex.evaluable[:, cols] & fila).sum()),
              "como_motivo": int((ex.evaluable[:, cols] & fila).sum())}]
    for cod, nombre in REGLAS.items():
        if nombre == "sin_fila":
            continue
        filas.append({"regla": nombre, "cumplen": int((ex.reglas[nombre][:, cols] & fila).sum()),
                      "como_motivo": int(((ex.codigo[:, cols] == cod) & fila).sum())})
    return pd.DataFrame(filas)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Recuento de días explicados por motivo")
    ap.add_argument("--config", "-c", default=None)
    a = ap.parse_args(argv)
    cfg = cargar_config(a.config)
    panel = construir_panel(cargar_datos(cfg))
    if cfg.baseline.get("diario", False):
        from .baseline import ajustar_metrica

        ventas = ajustar_metrica(panel.V, panel, cfg)
        tickets = ajustar_metrica(panel.K, panel, cfg)
        ex = marcar_con_patron(panel, cfg, ventas, tickets)
    else:
        ex = marcar(panel, cfg)
    r = recuento(panel, ex)
    print(r.to_string(index=False))
    c = ex.cierres_largos
    print(f"\nCierres de {_params(cfg)['cierre_largo_dias']} días o más: {len(c)} en {c.restaurante_id.nunique()} restaurantes")


if __name__ == "__main__":
    main()
