"""Explicación en lenguaje de negocio (determinista, sin IA) y recomendación de revisión.

Regla de oro: ningún término técnico llega al usuario. La traducción está en docs/DICCIONARIO_NEGOCIO.md.
Estas plantillas son además la "ficha de hechos" que recibe el modelo generativo: la IA solo puede
reformular lo que aquí está calculado, nunca inventar cifras ni causas.
"""
from __future__ import annotations

import math

import pandas as pd

TIPO_NEGOCIO = {
    "puntual": "Día atípico",
    "cambio_nivel": "Cambio de nivel sostenido",
    "cambio_tendencia": "Cambio de tendencia",
    "recuperacion": "Vuelta a niveles previos",
    "mercado": "Movimiento general del mercado",
}
FLAG_NEGOCIO = {"festivo": "festivo", "no_lectivo": "periodo no lectivo", "evento": "evento señalado", "campania": "campaña activa"}


def eur(x: float) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/d"
    return f"{x:,.0f}".replace(",", ".").replace("-", "−") + " €"


def pct(x: float, signo: bool = True) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/d"
    s = f"{x:+.1f}" if signo else f"{abs(x):.1f}"
    return s.replace(".", ",").replace("-", "−") + " %"


def fecha(f) -> str:
    f = pd.Timestamp(f)
    meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    return f"{f.day} {meses[f.month - 1]} {f.year}"


def _sujeto(a) -> str:
    if a["tipo_alerta"] == "mercado":
        return a["restaurante"]
    if a["canal"] == "Todos los canales":
        return a["restaurante"]
    return f"{a['canal']} de {a['restaurante']}"


def _frase_palanca(a) -> str:
    tk, tm = pct(a["tickets_pct"]), pct(a["ticket_medio_pct"])
    if a["palanca"] == "tickets":
        return f"Viene del número de tickets ({tk}); el ticket medio se mantiene ({tm})."
    if a["palanca"] == "ticket_medio":
        return f"El número de tickets es normal ({tk}); lo que cambia es el ticket medio ({tm})."
    return f"Se mueven tanto los tickets ({tk}) como el ticket medio ({tm})."


def _frase_contexto(a) -> str:
    partes = []
    c = abs(a["comparables_pct"])
    if a["tipo_alerta"] != "mercado":
        if c < 3:
            partes.append("Los restaurantes comparables se comportaron con normalidad, así que es algo propio de este local.")
        else:
            partes.append(f"Los restaurantes comparables se movieron un {pct(a['comparables_pct'])} en el mismo periodo; "
                          f"esa parte ya está descontada, la cifra es lo propio de este local.")
    cal = [FLAG_NEGOCIO[x] for x in str(a["calendario"]).split(", ") if x in FLAG_NEGOCIO]
    if cal:
        nombres = f" ({a['calendario_nombres']})" if a.get("calendario_nombres") else ""
        partes.append(f"Coincide con {', '.join(cal)}{nombres}; su efecto habitual ya está descontado.")
    elif a["dias"] <= 7:
        partes.append("No coincide con festivos, eventos ni campañas.")
    if a.get("calendario_cerca"):
        partes.append("Ojo: está pegada a un festivo o evento (posible efecto puente).")
    return " ".join(partes)


def titulo(a) -> str:
    verbo = "cae" if a["direccion"] == "caída" else "sube"
    if a["tipo_alerta"] == "puntual":
        return f"{_sujeto(a)}: {verbo} {pct(a['desviacion_pct'], False)} el {fecha(a['fecha_inicio'])}"
    if a["tipo_alerta"] == "mercado":
        donde = "" if a["canal"] == "Todos los canales" else f" ({a['canal']})"
        return f"{a['restaurante']}{donde}: {verbo} {pct(a['desviacion_pct'], False)} el {fecha(a['fecha_inicio'])}"
    if a["tipo_alerta"] == "recuperacion":
        return f"{_sujeto(a)}: vuelve hacia su nivel previo desde el {fecha(a['fecha_inicio'])}"
    forma = "de forma gradual" if a["tipo_alerta"] == "cambio_tendencia" else "de forma sostenida"
    return f"{_sujeto(a)}: {verbo} {pct(a['desviacion_actual_pct'], False)} {forma} desde el {fecha(a['fecha_inicio'])}"


def explicar(a) -> str:
    mas = "menos" if a["direccion"] == "caída" else "más"
    t = a["tipo_alerta"]
    if t == "puntual":
        cuando = (f"el {a['dia_semana']} {fecha(a['fecha_inicio'])}" if a["dias"] == 1
                  else f"entre el {fecha(a['fecha_inicio'])} y el {fecha(a['fecha_fin'])} ({a['dias']} días)")
        txt = (f"{_sujeto(a)} vendió {eur(a['real_eur'])} {cuando}, un {pct(a['desviacion_pct'], False)} {mas} "
               f"de lo habitual para esos días ({eur(a['esperado_eur'])}). Diferencia: {eur(a['impacto_eur'])}. ")
        if a.get("canales_afectados"):
            txt += f"Afecta a varios canales: {a['canales_afectados']}. "
        return txt + _frase_palanca(a) + " " + _frase_contexto(a)
    if t == "mercado":
        donde = "" if a["canal"] == "Todos los canales" else f" en {a['canal']}"
        otros = f" También se ve en: {a['canales_afectados']}." if a.get("canales_afectados") else ""
        return (f"El {fecha(a['fecha_inicio'])}, los {a['n_restaurantes']} restaurantes de {a['restaurante'].replace('Mercado ', '')} "
                f"vendieron{donde} un {pct(a['desviacion_pct'], False)} {mas} de lo habitual ({eur(a['impacto_eur'])} en total)."
                f"{otros} Es un movimiento general, no de un local concreto: por eso es una sola alerta y no una por restaurante.")
    estado = "y sigue abierta" if a["estado"] == "abierta" else f"hasta el {fecha(a['fecha_fin'])}"
    if t == "recuperacion":
        return (f"Desde el {fecha(a['fecha_inicio'])}, {_sujeto(a)} vende un {pct(a['desviacion_actual_pct'], False)} {mas} que en "
                f"las semanas anteriores. Encaja con una vuelta a su nivel tras un cambio previo de signo contrario. "
                f"Alerta informativa: confirma que el episodio anterior se ha cerrado.")
    if t == "cambio_tendencia":
        cab = (f"{_sujeto(a)} viene {'perdiendo' if a['direccion'] == 'caída' else 'ganando'} ventas poco a poco desde el "
               f"{fecha(a['fecha_inicio'])} ({a['dias']} días, {estado}): ya está un {pct(a['desviacion_actual_pct'], False)} "
               f"{'por debajo' if a['direccion'] == 'caída' else 'por encima'} de su nivel anterior. ")
    else:
        cab = (f"Desde el {fecha(a['fecha_inicio'])}, {_sujeto(a)} vende de forma sostenida un "
               f"{pct(a['desviacion_actual_pct'], False)} {'por debajo' if a['direccion'] == 'caída' else 'por encima'} "
               f"de su nivel anterior ({a['dias']} días, {estado}). ")
    cab += f"Acumula {eur(a['impacto_eur'])} frente a lo esperado. "
    proy = a.get("impacto_proyectado_4s_eur")
    if proy is not None and not (isinstance(proy, float) and math.isnan(proy)):
        cab += f"Si sigue igual, serán unos {eur(proy)} en las próximas 4 semanas. "
    if a.get("canales_afectados"):
        cab += f"Afecta a varios canales: {a['canales_afectados']}. "
    return cab + _frase_palanca(a) + " " + _frase_contexto(a)


def recomendar(a) -> str:
    t, caida, canal, palanca = a["tipo_alerta"], a["direccion"] == "caída", a["canal"], a["palanca"]
    pasos = []
    if t == "mercado":
        return ("No revisar local a local. Buscar la causa común: meteorología, huelgas o eventos, incidencia general de "
                "TPV o de plataformas de delivery, o un festivo/evento que falte en el calendario.")
    if t == "recuperacion":
        return "Sin acción. Cerrar el seguimiento del episodio anterior y anotar la causa si se conoció."
    if caida and a["real_eur"] <= 0.15 * max(a["esperado_eur"], 1):
        pasos.append("Antes de nada, confirmar que no es un fallo de carga de datos o un cierre no registrado")
    if palanca == "ticket_medio":
        if caida:
            pasos.append("Revisar promociones y cupones activos, precios cargados en TPV y plataformas, y roturas de stock de productos de mayor precio")
        else:
            pasos.append("Verificar que precios y promociones están bien cargados; si es correcto, identificar qué productos lo explican")
    elif caida:
        if canal == "Delivery":
            pasos.append("Revisar disponibilidad en las plataformas (tienda pausada, horario, radio de reparto), tiempos de preparación y valoraciones")
        elif canal == "Drive":
            pasos.append("Revisar el carril (interfono, TPV, accesos u obras) y los tiempos de servicio")
        elif canal == "Todos los canales":
            pasos.append("Confirmar si hubo cierre total o parcial (avería, personal, suministro)")
            if t != "puntual":
                pasos.append("Si no, mirar el entorno: obras, accesos, apertura de competencia, cambios en el centro comercial")
        else:
            pasos.append("Revisar horario real de apertura, incidencias en sala (kioscos, TPV, climatización) y cambios en el entorno")
    else:
        pasos.append("Identificar la causa (evento local, cierre de un competidor, acción comercial) y asegurar stock y turnos")
        if t != "puntual":
            pasos.append("Si es sostenida, valorar si se puede replicar en locales comparables")
    if t == "cambio_tendencia":
        pasos.append("Abrir seguimiento semanal: la deriva es gradual y no se aprecia mirando día a día")
    if a.get("calendario_cerca"):
        pasos.append("Comprobar si es un puente no recogido en el calendario")
    return ". ".join(pasos) + "."


def ficha(a) -> dict:
    """Hechos verificados de una alerta: lo único que la IA generativa puede usar."""
    campos = ["alerta_id", "restaurante", "marca", "pais", "provincia", "zona", "tipologia", "canal", "tipo_alerta",
              "direccion", "fecha_inicio", "fecha_fin", "dias", "estado", "real_eur", "esperado_eur", "desviacion_pct",
              "impacto_eur", "desviacion_actual_pct", "impacto_proyectado_4s_eur", "palanca", "tickets_pct",
              "ticket_medio_pct", "comparables_pct", "calendario", "calendario_cerca", "calendario_nombres",
              "canales_afectados", "prioridad", "score", "confianza", "confianza_motivo", "alertas_previas_12m"]
    out = {}
    for c in campos:
        v = a.get(c) if hasattr(a, "get") else a[c]
        if isinstance(v, pd.Timestamp):
            v = v.strftime("%Y-%m-%d")
        elif isinstance(v, float) and math.isnan(v):
            v = None
        elif hasattr(v, "item"):
            v = v.item()
        out[c] = v
    out["tipo_alerta_negocio"] = TIPO_NEGOCIO.get(out["tipo_alerta"], out["tipo_alerta"])
    return out


def anotar(alertas: pd.DataFrame) -> pd.DataFrame:
    """Añade tipo de negocio, título, explicación y recomendación a la tabla de alertas."""
    if alertas.empty:
        return alertas
    al = alertas.copy()
    regs = al.to_dict("records")
    al["tipo_negocio"] = al.tipo_alerta.map(TIPO_NEGOCIO)
    al["titulo"] = [titulo(r) for r in regs]
    al["explicacion"] = [explicar(r) for r in regs]
    al["recomendacion"] = [recomendar(r) for r in regs]
    return al
