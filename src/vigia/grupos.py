"""Patrones en varios locales: desviaciones parecidas en varios locales que, sumadas, pesan más que una grande en uno.

Agrupa las alertas del día simulado (y de los días anteriores de la ventana) que comparten canal, sentido y motivo
(menos clientes o menos gasto por cliente) y algo más: provincia, comunidad, tipo de local, tamaño o ubicación.
Un grupo solo cuenta si reúne un mínimo de locales y si destaca frente a lo que cabría esperar por azar: de todos los
locales de la red con una alerta parecida, cuántos caerían en el ámbito según su peso en locales activos (binomial).
Así tres alertas en la mitad de la red no destacan, y diez en una provincia con el 20 % de los locales, sí.

Cada alerta suma en un solo grupo (el más fuerte), así que los euros en conjunto no cuentan nada dos veces.
No toca la entrega: `anomalias.csv` sale igual con y sin grupos. Solo usa datos hasta el día simulado.
El texto describe un patrón parecido y un posible origen común; nunca afirma que la causa sea la misma.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

import pandas as pd

from .config import Cfg, cargar_config

DIMENSIONES = ("provincia", "comunidad", "tipologia", "tamano", "ubicacion")
CANAL = {"sala": "Sala", "domicilio": "Domicilio", "autoking": "Autoking"}
TIPOLOGIA = {"fs": "de edificio propio", "il": "de calle o centro comercial", "dr": "drive", "fc": "de food court"}
TAMANO = {"p": "pequeños", "n": "de tamaño normal", "g": "grandes"}
UBICACION = {"ordinal": "de ubicación estándar", "mall": "de centro comercial", "city-center": "de centro ciudad",
             "touristic": "de zona turística"}
MOTIVO = {"clientes": "menos clientes", "gasto": "menos gasto por cliente"}
MOTIVO_SUBE = {"clientes": "más clientes", "gasto": "más gasto por cliente"}
REVISAR = {
    ("caida", "domicilio"): "si la plataforma de reparto, la zona de entrega o los tiempos funcionaron con normalidad",
    ("caida", "autoking"): "si hubo incidencias en los carriles, el equipo o los tiempos de servicio",
    ("caida", "sala"): "si hubo algo en común en el horario, la plantilla, las obras o el entorno de esos locales",
    ("subida", "domicilio"): "si hubo una promoción de reparto o un evento en la zona, y que el stock y la plantilla aguanten",
    ("subida", "autoking"): "si hubo un evento o desvíos de tráfico cerca, y que el stock y la plantilla aguanten",
    ("subida", "sala"): "si hubo un evento o una acción comercial en la zona, y que el stock y la plantilla aguanten",
}
GASTO = "si cambiaron los precios, las promociones o la carta en esos locales"


def _parametros(cfg: Cfg | None) -> dict:
    cfg = cfg if cfg is not None else cargar_config()
    return dict(cfg.get("grupos", {}))


def _lugar(v: str) -> str:
    from .reto_web import _nombre_prov
    return _nombre_prov(v)


def ambito_txt(dim: str, valor: str) -> str:
    """«de Galicia», «de food court»…: el trozo de frase que dice qué tienen en común."""
    if dim in ("provincia", "comunidad"):
        return f"de {_lugar(valor)}"
    return {"tipologia": TIPOLOGIA, "tamano": TAMANO, "ubicacion": UBICACION}[dim].get(valor, valor)


def binomial_cola(n: int, total: int, parte: float) -> float:
    """P(X ≥ n) con X ~ Binomial(total, parte): que tantos de los `total` locales con una alerta parecida caigan en el
    ámbito solo por azar, si el ámbito tiene esa `parte` de los locales activos."""
    if n <= 0:
        return 1.0
    if n > total:
        return 0.0
    parte = min(max(parte, 0.0), 1.0)
    return min(1.0, sum(math.comb(total, k) * parte ** k * (1 - parte) ** (total - k) for k in range(n, total + 1)))


def motivo(metrica: str) -> str:
    """Si solo se mueven las ventas, cambia el gasto por cliente; si se mueven los tickets, cambian los clientes."""
    return "gasto" if metrica == "ventas" else "clientes"


def puntos(eur: float, locales: int, p: dict) -> float:
    """Orden con los dos ejes: tamaño (euros en conjunto) y extensión (locales). Una alerta suelta es un grupo de 1."""
    imp = 1 - math.exp(-abs(eur) / float(p.get("impacto_ref_eur", 2500)))
    ext = 1 - math.exp(-(max(locales, 1) - 1) / float(p.get("extension_ref", 4)))
    wi, we = float(p.get("peso_impacto", 0.5)), float(p.get("peso_extension", 0.5))
    return round(100 * (wi * imp + we * ext) / (wi + we or 1), 1)


def cuadrante(eur_por_local: float, locales: int, p: dict) -> str:
    """Tamaño por euros de cada local (toda alerta ya se desvía mucho en %); extensión: un local o un grupo."""
    grande = abs(eur_por_local) >= float(p.get("grande_eur_local", 1000))
    return f"{'grande' if grande else 'pequeno'}_{'muchos' if locales > 1 else 'uno'}"


def _texto(g: dict) -> tuple[str, str]:
    verbo = "cae" if g["tipo"] == "caida" else "sube"
    quien = f"{g['locales']} locales {g['ambito_texto']}"
    que = (MOTIVO if g["tipo"] == "caida" else MOTIVO_SUBE)[g["motivo"]]
    dias = "hoy" if g["dias"] == 1 else f"en los últimos {g['dias']} días"
    texto = (f"{CANAL.get(g['canal'], g['canal'])} {verbo} en {quien} ({g['parte_pct']:.0f} % de los comparables), "
             f"con {que}, {dias}. Patrón parecido, posible origen común.")
    revisar = GASTO if g["motivo"] == "gasto" else REVISAR.get((g["tipo"], g["canal"]), "qué tienen en común")
    return texto, f"Conviene revisar {revisar}. Es una hipótesis: puede haber causas distintas en cada local."


def agrupar(alertas: pd.DataFrame, restaurantes: pd.DataFrame, activos: pd.DataFrame, dia: str,
            cfg: Cfg | None = None) -> list[dict]:
    """Patrones en varios locales del día `dia`, caídas o subidas.

    - alertas: restaurante_id, canal, fecha (AAAA-MM-DD), tipo (caida/subida), metrica, impacto_eur,
      desviacion_pct y alerta_id. Las posteriores a `dia` se descartan.
    - restaurantes: restaurante_id y las columnas de DIMENSIONES que haya.
    - activos: restaurante_id y canal de los locales con ventas el día simulado (los comparables).
    """
    p = _parametros(cfg)
    if alertas is None or alertas.empty or activos is None or activos.empty:
        return []
    ventana = int(p.get("ventana_dias", 2))
    desde = (date.fromisoformat(dia) - timedelta(days=ventana)).isoformat()
    dims = [d for d in p.get("dimensiones", DIMENSIONES) if d in restaurantes.columns]
    maestro = restaurantes.drop_duplicates("restaurante_id").set_index("restaurante_id")[dims]

    al = alertas[(alertas.fecha >= desde) & (alertas.fecha <= dia)].drop(columns=dims, errors="ignore")
    if al.empty:
        return []
    al["motivo"] = al.metrica.map(motivo)
    al = al.join(maestro, on="restaurante_id")
    act = activos.drop_duplicates(["restaurante_id", "canal"]).join(maestro, on="restaurante_id")

    minimo, p_max = int(p.get("min_locales", 3)), float(p.get("p_max", 0.01))
    min_parte = float(p.get("min_parte", 0.0))

    def medir(sub: pd.DataFrame, clave: tuple, dim: str, valor: str) -> dict | None:
        canal, tipo, mot = clave
        locales = sub.restaurante_id.nunique()
        if locales < minimo or not (sub.fecha == dia).any():
            return None
        comp = act[act.canal == canal]
        n_ambito = int((comp[dim] == valor).sum())
        if n_ambito < locales:
            n_ambito = locales
        if len(comp) - n_ambito < int(p.get("min_comparables_fuera", 10)):
            return None                      # sin red fuera del ámbito no hay con qué comparar (día compartido)
        parecidas = al[(al.canal == canal) & (al.tipo == tipo) & (al.motivo == mot)].restaurante_id.nunique()
        peso = n_ambito / len(comp)
        esperado = parecidas * peso
        prob = binomial_cola(locales, parecidas, peso)
        parte = locales / n_ambito
        if prob > p_max or parte < min_parte:
            return None
        por_local = sub.groupby("restaurante_id").desviacion_pct.mean()
        eur = float(sub.impacto_eur.sum())
        hoy = sub[sub.fecha == dia].restaurante_id.nunique()
        antes = sub[sub.fecha < dia].groupby("fecha").restaurante_id.nunique()
        g = {"canal": canal, "tipo": tipo, "motivo": mot, "ambito_tipo": dim, "ambito": valor,
             "ambito_texto": ambito_txt(dim, valor), "locales": int(locales), "comparables": n_ambito,
             "parte_pct": round(100 * parte, 1), "esperados_por_azar": round(esperado, 2), "probabilidad_azar": prob,
             "eur_conjunto": round(eur, 2), "pct_medio": round(float(por_local.mean()), 1),
             "dias": int((date.fromisoformat(dia) - date.fromisoformat(sub.fecha.min())).days + 1),
             "locales_hoy": int(hoy), "crece": bool(len(antes) and hoy > antes.max()),
             "restaurantes": sorted(sub.restaurante_id.unique().tolist()),
             "por_local": [{"restaurante_id": rid, "eur": round(float(s.impacto_eur.sum()), 2), "dias": int(s.fecha.nunique())}
                           for rid, s in sorted(sub.groupby("restaurante_id"), key=lambda x: -abs(x[1].impacto_eur.sum()))],
             "alertas": sorted(sub.alerta_id.tolist())}
        g["puntos"] = puntos(eur, locales, p)
        g["cuadrante"] = cuadrante(eur / locales, locales, p)
        return g

    candidatos = []
    for clave, sub in al.groupby(["canal", "tipo", "motivo"]):
        for dim in dims:
            for valor, s in sub[sub[dim].notna()].groupby(dim):
                g = medir(s, clave, dim, valor)
                if g:
                    candidatos.append((g, s))

    # Cada alerta en un solo grupo. Reclama antes lo más útil para actuar: el ámbito preferido (provincia, comunidad…)
    # y, dentro de él, el grupo con más puntos. El resto se vuelve a medir sin esas alertas.
    def _preferencia(x):
        return (dims.index(x[0]["ambito_tipo"]), -x[0]["puntos"], x[0]["probabilidad_azar"])

    usadas: set = set()
    grupos = []
    pendientes = sorted(candidatos, key=_preferencia)
    while pendientes:
        g, s = pendientes.pop(0)
        libre = s[~s.alerta_id.isin(usadas)]
        if len(libre) < len(s):
            g = medir(libre, (g["canal"], g["tipo"], g["motivo"]), g["ambito_tipo"], g["ambito"])
            if g:
                pendientes.append((g, libre))
                pendientes.sort(key=_preferencia)
            continue
        usadas.update(s.alerta_id)
        g["texto"], g["recomendacion"] = _texto(g)
        g["grupo_id"] = f"{dia.replace('-', '')}-{g['canal']}-{g['tipo']}-{g['motivo']}-{g['ambito_tipo']}-{g['ambito']}"
        g["probabilidad_azar"] = float(f"{g['probabilidad_azar']:.2e}")
        grupos.append(g)
    return sorted(grupos, key=lambda g: (-g["puntos"], g["grupo_id"]))


def ranking(grupos: list[dict], sueltas: pd.DataFrame, cfg: Cfg | None = None) -> list[dict]:
    """Qué mirar hoy por impacto conjunto: los grupos y las alertas que no están en ninguno, con los mismos puntos."""
    p = _parametros(cfg)
    en_grupo = {a for g in grupos for a in g["alertas"]}
    filas = [{"clase": "grupo", "id": g["grupo_id"], "puntos": g["puntos"], "eur": g["eur_conjunto"],
              "locales": g["locales"], "cuadrante": g["cuadrante"]} for g in grupos]
    for a in sueltas.itertuples():
        if a.alerta_id in en_grupo:
            continue
        filas.append({"clase": "alerta", "id": a.alerta_id, "puntos": puntos(a.impacto_eur, 1, p), "eur": float(a.impacto_eur),
                      "locales": 1, "cuadrante": cuadrante(a.impacto_eur, 1, p)})
    return sorted(filas, key=lambda f: (-f["puntos"], f["id"]))


def resumen(grupos: list[dict]) -> dict[str, Any]:
    """Recuentos sin datos de ningún local, para el PR y los registros."""
    return {"grupos": len(grupos), "locales": sum(g["locales"] for g in grupos),
            "por_cuadrante": pd.Series([g["cuadrante"] for g in grupos], dtype=object).value_counts().to_dict(),
            "por_ambito": pd.Series([g["ambito_tipo"] for g in grupos], dtype=object).value_counts().to_dict()}
