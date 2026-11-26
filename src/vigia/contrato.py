"""Contrato de datos: la forma de una alerta diaria y de las respuestas de la API.

Es el acuerdo entre detección, web y chatbot (explicado en docs/CONTRATO.md). Quien produce datos los comprueba con
`validar_alerta` o `validar_respuesta`; quien los consume puede trabajar con los ejemplos inventados de
tests/fixtures mientras el resto no existe. Si cambia algo aquí, se actualizan docs/CONTRATO.md y los ejemplos.

Sin dependencias: cada forma es un diccionario campo -> Campo y la comprobación devuelve la lista de problemas.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

CANALES = ("sala", "domicilio", "autoking")
TIPOS = ("caida", "subida")
METRICAS = ("ventas", "tickets", "ambas")
NIVELES = ("alta", "media", "baja")
ESTADOS = ("nueva", "continua", "repetida")
# Comprobaciones que explican por qué una alerta no es ruido. Las seis primeras son las de explicados.REGLAS
COMPROBACIONES = ("calendario", "apertura", "cierre", "reforma", "compartido", "pequeno", "variabilidad", "comparables")
ORIGENES = ("ia", "plantilla")
VALORACIONES = ("util", "conocida", "ruido", "")
ORDENES = ("prioridad", "impacto", "score", "fecha")
GRAFICOS = ("linea", "barras")
ROLES = ("persona", "vigia")
IDIOMAS = ("es", "pt", "it", "en")

PATRON_RESTAURANTE = r"R\d{3}"
PATRON_ALERTA = r"R\d{3}-(?:sala|domicilio|autoking)-\d{8}"


@dataclass(frozen=True)
class Campo:
    """Qué se espera de un campo. `forma` describe un objeto o, si el tipo es lista, cada uno de sus elementos."""
    tipo: str                         # texto · numero · entero · logico · fecha · objeto · lista
    doc: str = ""
    nulo: bool = False                # admite null
    opcional: bool = False            # puede no venir
    valores: tuple = ()               # valores cerrados (también para los elementos de una lista)
    patron: str = ""                  # expresión regular que debe cumplir el texto completo
    minimo: float | None = None
    maximo: float | None = None
    forma: dict[str, Campo] | None = None
    elementos: str = ""               # tipo de los elementos de una lista sin forma
    elementos_nulos: bool = False     # la lista admite null entre sus elementos


def T(doc: str = "", **k) -> Campo:
    return Campo("texto", doc, **k)


def N(doc: str = "", **k) -> Campo:
    return Campo("numero", doc, **k)


def Z(doc: str = "", **k) -> Campo:
    return Campo("entero", doc, **k)


def B(doc: str = "", **k) -> Campo:
    return Campo("logico", doc, **k)


def F(doc: str = "", **k) -> Campo:
    return Campo("fecha", doc, **k)


def O(forma: dict | None, doc: str = "", **k) -> Campo:
    return Campo("objeto", doc, forma=forma, **k)


def L(doc: str = "", **k) -> Campo:
    return Campo("lista", doc, **k)


# ------------------------------------------------------------------------------------------------ alerta diaria
MOTIVO = {
    "regla": T("Qué se ha comprobado", valores=COMPROBACIONES),
    "descartado": B("true: no explica la desviación, así que la alerta se sostiene"),
    "texto": T("Frase en lenguaje de negocio"),
}

ALERTA = {
    "alerta_id": T("restaurante-canal-AAAAMMDD; lo construye `alerta_id()`", patron=PATRON_ALERTA),
    "restaurante_id": T(patron=PATRON_RESTAURANTE),
    "canal": T(valores=CANALES),
    "fecha": F("Día de la desviación"),
    "tipo": T("Por debajo o por encima de lo esperado", valores=TIPOS),
    "score": N("Seguridad de la alerta; mayor es más segura. Ordena anomalias.csv", minimo=0),
    "metrica": T("Qué se desvía", valores=METRICAS),
    "ventas": N("Ventas del día, en € escalados", minimo=0),
    "ventas_esperadas": N("Ventas habituales de ese día", minimo=0),
    "tickets": Z("Tickets del día", minimo=0),
    "tickets_esperados": N("Tickets habituales de ese día", minimo=0),
    "desviacion_pct": N("Desviación, en %, de la métrica que manda; con «ambas», la de ventas"),
    "impacto_eur": N("ventas − ventas_esperadas. En una subida solo de tickets puede ser negativo"),
    "prioridad": T("Orden de negocio: euros, rareza y urgencia", valores=NIVELES),
    "prioridad_puntos": N("La misma prioridad de 0 a 100, para ordenar", minimo=0, maximo=100),
    "urgencia": T("Días seguidos, varios canales y repetición reciente", valores=NIVELES),
    "confianza": T(valores=NIVELES),
    "estado": T("Frente a los 28 días anteriores", valores=ESTADOS),
    "motivos": L("Por qué no es ruido", forma=MOTIVO),
    "explicacion": T("Versión larga: qué pasó, frente a qué, por qué no lo explica el calendario ni la red"),
    "explicacion_corta": T("Una frase, para la lista"),
    "recomendacion": T("Qué conviene revisar; siempre como hipótesis"),
    "desglose_prioridad": O(None, "Partes de la prioridad (nombre -> puntos)", opcional=True),
    "canales_afectados": L("Otros canales del local con alerta ese día", opcional=True, valores=CANALES,
                           elementos="texto"),
    "dias_seguidos": Z("Días consecutivos con alerta hasta hoy, este incluido", opcional=True, minimo=1),
    "contexto": T("Si el local ya venía bajando o subiendo", opcional=True, nulo=True),
}

# anomalias.csv: nombre de columna -> campo de la alerta. Las cuatro primeras son obligatorias
COLUMNAS_ENTREGA = {"restaurante_id": "restaurante_id", "canal": "canal", "fecha": "fecha", "tipo": "tipo",
                    "score": "score", "impacto_estimado_eur": "impacto_eur", "prioridad": "prioridad",
                    "explicacion": "explicacion", "recomendacion": "recomendacion"}

# ------------------------------------------------------------------------------------------------ piezas de la API
RESTAURANTE = {
    "restaurante_id": T(patron=PATRON_RESTAURANTE),
    "marca": T(),
    "comunidad": T(nulo=True),
    "provincia": T("null en los restaurantes sin datos de maestro", nulo=True),
    "tipologia": T("fs, il, dr o fc, tal como viene; el texto lo pone la web", nulo=True),
    "tamano": T(nulo=True),
    "ubicacion": T(nulo=True),
    "canales": L("Canales con ventas hasta el día simulado", valores=CANALES, elementos="texto"),
}

AVISO_RED = {
    "ambito": T("España o la comunidad"),
    "canal": T(valores=CANALES, nulo=True),
    "tipo": T(valores=TIPOS),
    "restaurantes": Z(minimo=1),
    "texto": T(),
}

GRUPO_LOCAL = {
    "restaurante_id": T(patron=PATRON_RESTAURANTE),
    "eur": N("Suma de sus alertas en el patrón"),
    "dias": Z("Días con alerta en el patrón", minimo=1),
}

GRUPO = {
    "grupo_id": T("día-canal-tipo-motivo-ámbito; estable para el mismo día"),
    "canal": T(valores=CANALES),
    "tipo": T(valores=TIPOS),
    "motivo": T("clientes: se mueven los tickets; gasto: solo el gasto por cliente", valores=("clientes", "gasto")),
    "ambito_tipo": T("Lo que tienen en común", valores=("provincia", "comunidad", "tipologia", "tamano", "ubicacion")),
    "ambito": T("Valor tal como viene en el maestro; la web lo traduce"),
    "ambito_texto": T("«de Galicia», «de food court»…"),
    "locales": Z("Locales del grupo; cada alerta suma en un solo grupo", minimo=1),
    "comparables": Z("Locales activos del ámbito con ese canal el día simulado", minimo=1),
    "parte_pct": N("locales / comparables, en %", minimo=0, maximo=100),
    "esperados_por_azar": N("Locales que cabría esperar por el peso del ámbito en la red", minimo=0),
    "probabilidad_azar": N("P(tantos o más solo por azar), binomial", minimo=0, maximo=1),
    "eur_conjunto": N("Suma de impacto_eur de sus alertas (escalado por local)"),
    "pct_medio": N("Desviación media por local, en %"),
    "dias": Z("Desde la primera alerta del grupo hasta el día simulado", minimo=1),
    "locales_hoy": Z("Locales con alerta el día simulado", minimo=1),
    "crece": B("Hoy hay más locales que cualquier día anterior del grupo"),
    "puntos": N("Orden conjunto: tamaño (euros) y extensión (locales)", minimo=0, maximo=100),
    "cuadrante": T(valores=("grande_muchos", "pequeno_muchos", "grande_uno", "pequeno_uno")),
    "restaurantes": L(elementos="texto"),
    "por_local": L("Lo de cada local en el patrón; suma eur_conjunto", forma=GRUPO_LOCAL),
    "alertas": L("alerta_id de las alertas que suma", elementos="texto"),
    "texto": T("Patrón parecido, posible origen común; nunca afirma la causa"),
    "recomendacion": T("Qué conviene revisar; siempre como hipótesis"),
}

RESUMEN = {
    "alertas": Z(minimo=0),
    "alertas_altas": Z(minimo=0),
    "eur_por_debajo": N("Suma de impactos negativos", maximo=0),
    "eur_por_encima": N("Suma de impactos positivos", minimo=0),
    "restaurantes_revisados": Z(minimo=0),
    "restaurantes_con_alerta": Z(minimo=0),
}

PUNTO = {
    "fecha": F(),
    "ventas": N("null: sin fila ese día", nulo=True, minimo=0),
    "ventas_esperadas": N(nulo=True, minimo=0),
    "ventas_banda": L("[inferior, superior] de lo normal", nulo=True, elementos="numero"),
    "tickets": N(nulo=True, minimo=0),
    "tickets_esperados": N(nulo=True, minimo=0),
    "tickets_banda": L("[inferior, superior] de lo normal", nulo=True, elementos="numero"),
    "evaluable": B(),
    "motivo_exclusion": T("En lenguaje de negocio; null si se evalúa", nulo=True),
    "alerta_id": T(nulo=True, patron=PATRON_ALERTA),
}

PUNTO_RED = {
    "fecha": F(),
    "ventas": N("Suma de la red en los días que se pueden comparar", minimo=0),
    "ventas_esperadas": N("Lo habitual de esos mismos restaurantes y canales", minimo=0),
    "desviacion_pct": N("ventas frente a lo habitual, en %; null si no hay nada que comparar", nulo=True),
    "restaurantes": Z("Restaurantes con ventas ese día", minimo=0),
    "alertas": Z(minimo=0),
    "caidas": Z(minimo=0),
    "subidas": Z(minimo=0),
}

LOCAL_RED = {
    "restaurante_id": T(patron=PATRON_RESTAURANTE),
    "desviacion_pct": N("Últimos 7 días hasta el día simulado, frente a lo habitual", nulo=True),
    "alertas": Z("Alertas del día simulado", minimo=0),
}

HERRAMIENTA = {"nombre": T(), "argumentos": O(None)}

GRAFICO = {
    "tipo": T(valores=GRAFICOS),
    "titulo": T(),
    "unidad": T("€, tickets o %"),
    "etiquetas": L("Eje horizontal", elementos="texto"),
    "series": L("Una o varias, todas con tantos valores como etiquetas",
                forma={"nombre": T(), "valores": L(elementos="numero", elementos_nulos=True)}),
}

# ------------------------------------------------------------------------------------------------ respuestas
RESPUESTAS: dict[str, dict[str, Campo]] = {
    "estado": {
        "servidor": B(),
        "ia": B("Hay modelo conectado"),
        "proveedor": T(nulo=True),
        "modelo": T(nulo=True),
        "dia_simulado": F(),
        "primera_fecha": F("Primer día que se puede pedir"),
        "ultima_fecha": F("Último día con datos"),
        "sinteticos": B("Los datos son inventados"),
    },
    "dia": {
        "dia_simulado": F(),
        "resumen": O(RESUMEN),
        "alertas": L("Las del día, de más a menos prioridad", forma=ALERTA),
        "avisos_red": L("Días compartidos: no son alertas de un local", forma=AVISO_RED),
        "grupos": L("Patrones en varios locales (caídas o subidas), de más a menos puntos. No cambian la entrega", forma=GRUPO),
    },
    "historico": {
        "dia_simulado": F(),
        "total": Z("Alertas que cumplen el filtro", minimo=0),
        "pagina": Z(minimo=1),
        "por_pagina": Z(minimo=1),
        "alertas": L(forma=ALERTA),
    },
    "serie": {
        "dia_simulado": F(),
        "restaurante_id": T(patron=PATRON_RESTAURANTE),
        "canal": T(valores=CANALES),
        "puntos": L("Un elemento por día del rango, sin saltos", forma=PUNTO),
    },
    "red": {
        "dia_simulado": F(),
        "puntos": L("Un elemento por día del rango, sin saltos", forma=PUNTO_RED),
        "locales": L("Cada restaurante con datos en los 7 días hasta el día simulado", forma=LOCAL_RED),
    },
    "restaurante": {
        "dia_simulado": F(),
        "restaurante": O(RESTAURANTE),
        "ultimas_alertas": L("De la más reciente a la más antigua", forma=ALERTA),
    },
    "copilot": {
        "dia_simulado": F(),
        "texto": T(),
        "origen": T(valores=ORIGENES),
        "aviso": T("Por qué no ha redactado la IA", nulo=True),
        "herramientas": L("Qué se ha consultado, en orden", forma=HERRAMIENTA),
        "tarjetas": L("Alertas que se pueden abrir", forma=ALERTA),
        "grafico": O(GRAFICO, nulo=True),
    },
    "feedback": {"guardado": B()},
    "error": {"error": T("Qué ha pasado"), "que_hacer": T("Cómo se arregla", nulo=True)},
}

# ------------------------------------------------------------------------------------------------ peticiones
_FECHA = F("Día simulado; por defecto, el último con datos", opcional=True)
PETICIONES: dict[str, dict[str, Campo]] = {
    "estado": {},
    "dia": {"fecha": _FECHA},
    "historico": {
        "fecha": _FECHA, "desde": F(opcional=True), "hasta": F(opcional=True), "comunidad": T(opcional=True),
        "provincia": T(opcional=True), "canal": T(opcional=True, valores=CANALES),
        "tipo": T(opcional=True, valores=TIPOS), "prioridad": T(opcional=True, valores=NIVELES),
        "buscar": T("Identificador de restaurante, o parte", opcional=True),
        "orden": T("De mayor a menor; por defecto, prioridad", opcional=True, valores=ORDENES),
        "pagina": Z("Desde 1", opcional=True, minimo=1),
        "por_pagina": Z("Por defecto 50", opcional=True, minimo=1, maximo=200),
    },
    "serie": {"fecha": _FECHA, "restaurante": T(patron=PATRON_RESTAURANTE), "canal": T(valores=CANALES),
              "desde": F(opcional=True), "hasta": F(opcional=True)},
    "red": {"fecha": _FECHA, "desde": F(opcional=True), "hasta": F(opcional=True)},
    "restaurante": {"fecha": _FECHA, "id": T(patron=PATRON_RESTAURANTE)},
    "copilot": {
        "fecha": _FECHA, "pregunta": T(),
        "alerta_id": T("Alerta abierta, si la hay", opcional=True, nulo=True),
        "idioma": T(opcional=True, valores=IDIOMAS),
        "historial": L("Turnos anteriores, del más antiguo al más reciente", opcional=True,
                       forma={"rol": T(valores=ROLES), "texto": T()}),
        "tareas": L("Las tareas de la app, que viven en el navegador", opcional=True,
                    forma={"texto": T(), "estado": T(valores=("pend", "curso", "hecho")),
                           "alerta_id": T(opcional=True, nulo=True)}),
    },
    "feedback": {"fecha": _FECHA, "alerta_id": T(patron=PATRON_ALERTA),
                 "valor": T("Vacío: se retira la valoración", valores=VALORACIONES)},
}

METODOS = {"estado": "GET", "dia": "GET", "historico": "GET", "serie": "GET", "red": "GET", "restaurante": "GET",
           "copilot": "POST", "feedback": "POST"}


# ------------------------------------------------------------------------------------------------ utilidades
def alerta_id(restaurante_id: str, canal: str, fecha: Any) -> str:
    """Identificador estable: el mismo restaurante, canal y día dan siempre el mismo."""
    return f"{restaurante_id}-{canal}-{str(fecha)[:10].replace('-', '')}"


def _es_fecha(v: Any) -> bool:
    if not (isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)):
        return False
    try:
        date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _es_numero(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


_TIPO = {
    "texto": lambda v: isinstance(v, str),
    "numero": _es_numero,
    "entero": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "logico": lambda v: isinstance(v, bool),
    "fecha": _es_fecha,
    "objeto": lambda v: isinstance(v, dict),
    "lista": lambda v: isinstance(v, list),
}


def _validar_campo(v: Any, c: Campo, ruta: str) -> list[str]:
    if v is None:
        return [] if c.nulo else [f"{ruta}: no puede ser null"]
    if not _TIPO[c.tipo](v):
        return [f"{ruta}: se esperaba {c.tipo} y llega {v!r}"]
    if c.tipo == "lista":
        out = []
        for i, x in enumerate(v):
            r = f"{ruta}[{i}]"
            if c.forma is not None:
                out += _validar_campo(x, Campo("objeto", forma=c.forma), r)
            elif c.elementos:
                out += _validar_campo(x, Campo(c.elementos, valores=c.valores, nulo=c.elementos_nulos), r)
        return out
    if c.tipo == "objeto":
        return validar(v, c.forma, ruta) if c.forma is not None else []
    if c.valores and v not in c.valores:
        return [f"{ruta}: {v!r} no es uno de {', '.join(repr(x) for x in c.valores)}"]
    if c.patron and not re.fullmatch(c.patron, v):
        return [f"{ruta}: {v!r} no cumple el formato {c.patron}"]
    if c.minimo is not None and v < c.minimo:
        return [f"{ruta}: {v} es menor que {c.minimo:g}"]
    if c.maximo is not None and v > c.maximo:
        return [f"{ruta}: {v} es mayor que {c.maximo:g}"]
    return []


def validar(obj: Any, forma: dict[str, Campo], ruta: str = "") -> list[str]:
    """Problemas de `obj` frente a `forma`. Lista vacía: cumple. Un campo que no está en el contrato es un problema."""
    if not isinstance(obj, dict):
        return [f"{ruta or 'raíz'}: se esperaba un objeto y llega {type(obj).__name__}"]
    pre = f"{ruta}." if ruta else ""
    out = [f"{pre}{k}: falta" for k, c in forma.items() if k not in obj and not c.opcional]
    out += [f"{pre}{k}: no está en el contrato" for k in obj if k not in forma]
    for k, c in forma.items():
        if k in obj:
            out += _validar_campo(obj[k], c, f"{pre}{k}")
    return out


def validar_alerta(a: Any, ruta: str = "alerta") -> list[str]:
    """Forma de la alerta y coherencia entre sus campos."""
    out = validar(a, ALERTA, ruta)
    if out:
        return out
    if a["alerta_id"] != alerta_id(a["restaurante_id"], a["canal"], a["fecha"]):
        out.append(f"{ruta}.alerta_id: no corresponde a su restaurante, canal y fecha")
    if abs(a["impacto_eur"] - (a["ventas"] - a["ventas_esperadas"])) > 0.02:
        out.append(f"{ruta}.impacto_eur: no es ventas − ventas_esperadas")
    if (a["desviacion_pct"] < 0) != (a["tipo"] == "caida") or a["desviacion_pct"] == 0:
        out.append(f"{ruta}.desviacion_pct: el signo no corresponde a «{a['tipo']}»")
    real, esperado = (("tickets", "tickets_esperados") if a["metrica"] == "tickets" else ("ventas", "ventas_esperadas"))
    # 1 punto de margen: lo esperado llega redondeado y en canales pequeños se nota
    if a[esperado] > 0 and abs(a["desviacion_pct"] - (a[real] / a[esperado] - 1) * 100) > 1:
        out.append(f"{ruta}.desviacion_pct: no sale de {real} y {esperado}")
    if a["canal"] in a.get("canales_afectados", []):
        out.append(f"{ruta}.canales_afectados: incluye su propio canal")
    return out


def _alertas(obj: Any, ruta: str = ""):
    """Todas las alertas que hay dentro de una respuesta, con su ruta."""
    if isinstance(obj, dict):
        if "alerta_id" in obj and "score" in obj:
            yield ruta, obj
        for k, v in obj.items():
            yield from _alertas(v, f"{ruta}.{k}" if ruta else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _alertas(v, f"{ruta}[{i}]")


def _fechas(obj: Any, ruta: str = ""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            r = f"{ruta}.{k}" if ruta else k
            if k in ("fecha", "dia_simulado") and _es_fecha(v):
                yield r, v
            else:
                yield from _fechas(v, r)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _fechas(v, f"{ruta}[{i}]")


def validar_respuesta(nombre: str, obj: Any, dia_simulado: str | None = None) -> list[str]:
    """Comprueba la respuesta de /api/<nombre>: forma, alertas y que nada sea posterior al día simulado.

    `dia_simulado` es el día que se pidió; si no se indica, se usa el de la propia respuesta.
    """
    out = validar(obj, RESPUESTAS[nombre])
    if out:
        return out
    for ruta, a in _alertas(obj):
        out += validar_alerta(a, ruta)
    corte = dia_simulado or obj.get("dia_simulado")
    if dia_simulado and obj.get("dia_simulado", dia_simulado) != dia_simulado:
        out.append("dia_simulado: no es el que se pidió")
    if corte:
        out += [f"{r}: {f} es posterior al día simulado ({corte})" for r, f in _fechas(obj) if f > corte]
    if nombre == "dia":
        out += [f"alertas[{i}].fecha: no es del día simulado" for i, a in enumerate(obj["alertas"])
                if a["fecha"] != obj["dia_simulado"]]
        orden = [a["prioridad_puntos"] for a in obj["alertas"]]
        if orden != sorted(orden, reverse=True):
            out.append("alertas: no van de más a menos prioridad")
    if nombre == "historico" and len(obj["alertas"]) > obj["por_pagina"]:
        out.append("alertas: hay más que por_pagina")
    if nombre in ("serie", "red"):
        dias = [datetime.fromisoformat(p["fecha"]).toordinal() for p in obj["puntos"]]
        if dias != list(range(dias[0], dias[0] + len(dias))) if dias else False:
            out.append("puntos: faltan días o están desordenados")
    if nombre == "copilot" and obj["grafico"]:
        n = len(obj["grafico"]["etiquetas"])
        out += [f"grafico.series[{i}].valores: no hay uno por etiqueta"
                for i, s in enumerate(obj["grafico"]["series"]) if len(s["valores"]) != n]
    return out


def validar_peticion(nombre: str, datos: Any) -> list[str]:
    """Comprueba los parámetros o el cuerpo de una petición, ya convertidos a su tipo."""
    return validar(datos, PETICIONES[nombre])
