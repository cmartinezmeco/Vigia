"""Genera los ejemplos del contrato: 5 restaurantes, 60 días y 20 alertas, todo INVENTADO.

Los identificadores (R901 a R905) no existen en los datos del reto. Mismo resultado en cada ejecución:
    python tests/fixtures/generar.py
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from vigia.api import resumen_red
from vigia.contrato import alerta_id

AQUI = Path(__file__).parent
HOY = date(2026, 9, 30)
DIAS = [HOY - timedelta(days=59 - i) for i in range(60)]
FESTIVO = date(2026, 8, 15)
# id, comunidad, provincia, tipología, tamaño, ubicación, {canal: (ventas habituales, ticket medio)}
LOCALES = [
    ("R901", "madrid", "madrid", "fs", "g", "ordinal", {"sala": (3200, 12.0), "domicilio": (1500, 21.0), "autoking": (1300, 13.5)}),
    ("R902", "andalucia", "sevilla", "il", "n", "city-center", {"sala": (2400, 11.5), "domicilio": (1100, 20.5)}),
    ("R903", "cataluna", "barcelona", "il", "n", "mall", {"sala": (2100, 11.8)}),
    ("R904", "galicia", "pontevedra", "fs", "n", "ordinal", {"sala": (1900, 11.2), "domicilio": (800, 20.0), "autoking": (900, 13.0)}),
    ("R905", None, None, None, None, None, {"sala": (1700, 11.9), "domicilio": (950, 21.5)}),     # sin datos de maestro
]
SEMANA = [0.86, 0.85, 0.88, 0.94, 1.18, 1.30, 1.12]
# restaurante, canal, días antes de hoy, factor de ventas, factor de tickets
ANOMALIAS = [
    ("R901", "domicilio", 0, 0.38, 0.40), ("R902", "sala", 0, 1.85, 1.80), ("R904", "autoking", 0, 0.45, 0.43),
    ("R904", "domicilio", 0, 0.50, 0.52), ("R905", "sala", 0, 0.55, 0.93), ("R903", "sala", 0, 0.97, 1.75),
    ("R901", "domicilio", 1, 0.42, 0.41), ("R905", "domicilio", 1, 1.90, 1.85),
    ("R901", "domicilio", 2, 0.48, 0.50), ("R902", "domicilio", 3, 0.35, 0.36), ("R901", "autoking", 5, 1.75, 1.70),
    ("R904", "sala", 8, 0.52, 0.55), ("R903", "sala", 12, 0.40, 0.42), ("R902", "sala", 16, 0.50, 0.49),
    ("R905", "sala", 20, 1.95, 1.90), ("R904", "autoking", 24, 0.30, 0.28), ("R901", "sala", 29, 1.70, 1.66),
    ("R902", "domicilio", 33, 1.80, 1.82), ("R903", "sala", 38, 0.45, 0.47), ("R904", "domicilio", 41, 0.42, 0.45),
]
NOMBRE = {"sala": "la sala", "domicilio": "el domicilio", "autoking": "el autoking"}


def _cambio(tipo, rid, canal, com, pro, lugar, direccion, ini, aviso, fin, estado, pct, eur, locales=1, en_zona=False):
    dias = (date.fromisoformat(fin) - date.fromisoformat(ini)).days + 1
    return {"tipo_alerta": tipo, "ambito": "local" if rid else "comunidad", "lugar": lugar, "restaurante_id": rid,
            "canal": canal, "comunidad": com, "provincia": pro, "direccion": direccion, "fecha_inicio": ini,
            "fecha_aviso": aviso, "fecha_fin": fin, "dias": dias, "estado": estado, "desviacion_pct": pct,
            "impacto_eur": eur, "locales": locales, "en_zona": en_zona}


# Cambios de nivel, de tendencia y zonas (salida_app.cambios), inventados. El último se avisa después de HOY: no se ve
CAMBIOS = [
    _cambio("cambio_nivel", "R901", "sala", "madrid", "madrid", "Madrid", "caida", "2026-09-08", "2026-09-15",
            "2026-09-30", "abierta", -18.4, -13250.6),
    _cambio("cambio_tendencia", "R904", "domicilio", "galicia", "pontevedra", "Pontevedra", "caida", "2026-08-24",
            "2026-09-14", "2026-09-30", "abierta", -22.7, -6810.3, en_zona=True),
    _cambio("movimiento_zona", None, None, "galicia", None, "Galicia", "caida", "2026-09-03", "2026-09-23",
            "2026-09-30", "abierta", -6.1, -9420.0),
    _cambio("cambio_tendencia", "R902", "sala", "andalucia", "sevilla", "Sevilla", "subida", "2026-08-05",
            "2026-08-26", "2026-09-12", "cerrada", 14.2, 8730.4),
    _cambio("cambio_nivel", "R903", "sala", "cataluna", "barcelona", "Barcelona", "subida", "2026-09-25",
            "2026-10-02", "2026-10-09", "abierta", 25.3, 3120.0),
]
REVISAR = {
    ("sala", "caida"): "Conviene revisar si hubo cierre parcial, falta de personal o una avería en los kioscos.",
    ("sala", "subida"): "Conviene confirmar si hubo un evento cerca y si el personal fue suficiente.",
    ("domicilio", "caida"): "Conviene revisar si las plataformas de reparto estuvieron activas y con qué tiempos.",
    ("domicilio", "subida"): "Conviene revisar si hubo una promoción de reparto y si se cumplieron los tiempos.",
    ("autoking", "caida"): "Conviene revisar si el carril o la caja del autoking estuvieron cortados.",
    ("autoking", "subida"): "Conviene revisar el tiempo de cola y si hubo un corte de tráfico cercano.",
}
COMPROBADO = [("calendario", "No era festivo, víspera ni fecha especial en su provincia."),
              ("apertura", "El local y el canal llevan más de 8 semanas abiertos."),
              ("cierre", "No consta un cierre definitivo próximo."),
              ("reforma", "No hubo un cierre largo en los días cercanos."),
              ("compartido", "El resto de restaurantes de su comunidad se comportó con normalidad."),
              ("pequeno", "Es un canal con ventas suficientes para comparar."),
              ("variabilidad", "Se sale claramente de lo que este local suele variar."),
              ("comparables", "Los restaurantes comparables vendieron lo habitual ese día.")]


def _coma(v: float) -> str:
    return f"{abs(v):,.0f}".replace(",", ".")


def series() -> dict:
    """(restaurante, canal) -> puntos de los 60 días."""
    rnd, out = random.Random(27), {}
    marcas = {(r, c, HOY - timedelta(days=d)): (fv, fk) for r, c, d, fv, fk in ANOMALIAS}
    for rid, *_, canales in LOCALES:
        for canal, (base, tm) in canales.items():
            puntos = []
            for d in DIAS:
                ev = round(base * SEMANA[d.weekday()] * (1.1 if d == FESTIVO else 1), 2)
                ek = round(ev / tm, 1)
                fv, fk = marcas.get((rid, canal, d)) or (lambda f: (f, f * rnd.uniform(0.98, 1.02)))(rnd.uniform(0.93, 1.07))
                cerrado = rid == "R903" and d in (date(2026, 8, 24), date(2026, 8, 25))          # hueco: sin fila
                fest = d == FESTIVO
                anom = (rid, canal, d) in marcas
                puntos.append({
                    "fecha": d.isoformat(), "ventas": None if cerrado else round(ev * fv, 2), "ventas_esperadas": ev,
                    "ventas_banda": [round(ev * 0.8, 2), round(ev * 1.2, 2)],
                    "tickets": None if cerrado else max(1, round(ek * fk)), "tickets_esperados": ek,
                    "tickets_banda": [round(ek * 0.8, 1), round(ek * 1.2, 1)],
                    "evaluable": not (cerrado or fest),
                    "motivo_exclusion": "Sin ventas ese día" if cerrado else "Festivo nacional" if fest else None,
                    "alerta_id": alerta_id(rid, canal, d) if anom else None})
            out[rid, canal] = puntos
    return out


def alertas(ser: dict) -> list[dict]:
    claves = {(r, c, HOY - timedelta(days=d)) for r, c, d, *_ in ANOMALIAS}
    out = []
    for rid, canal, atras, fv, fk in ANOMALIAS:
        f = HOY - timedelta(days=atras)
        p = next(x for x in ser[rid, canal] if x["fecha"] == f.isoformat())
        raro_v, raro_k = abs(fv - 1) > 0.3, abs(fk - 1) > 0.3
        metrica = "ambas" if raro_v and raro_k else "ventas" if raro_v else "tickets"
        real, esp = ("tickets", "tickets_esperados") if metrica == "tickets" else ("ventas", "ventas_esperadas")
        desv = round((p[real] / p[esp] - 1) * 100, 1)
        tipo = "caida" if desv < 0 else "subida"
        impacto = round(p["ventas"] - p["ventas_esperadas"], 2)
        racha = 1
        while (rid, canal, f - timedelta(days=racha)) in claves:
            racha += 1
        previas = any((rid, canal, f - timedelta(days=k)) in claves for k in range(2, 29))
        otros = [c for c in ("sala", "domicilio", "autoking") if c != canal and (rid, c, f) in claves]
        urg = "alta" if racha > 2 or otros else "media" if racha > 1 or previas else "baja"
        partes = {"euros": round(min(50, abs(impacto) / 40), 1), "rareza": round(min(30, abs(desv) / 3), 1),
                  "urgencia": {"alta": 20, "media": 12, "baja": 4}[urg]}
        puntos = round(sum(partes.values()), 1)
        nivel = "alta" if puntos >= 60 else "media" if puntos >= 40 else "baja"
        cosa = "los tickets" if metrica == "tickets" else "las ventas"
        sube = "por debajo" if tipo == "caida" else "por encima"
        corta = f"{NOMBRE[canal].capitalize()} queda un {_coma(desv)} % {sube} de lo habitual en {cosa}."
        larga = (f"En {NOMBRE[canal]}, {cosa} quedaron un {_coma(desv)} % {sube} de lo habitual para ese día de la semana. "
                 f"La diferencia en ventas es de {_coma(impacto)} €. "
                 "No era festivo ni víspera en su provincia y los restaurantes comparables vendieron lo habitual.")
        out.append({
            "alerta_id": alerta_id(rid, canal, f), "restaurante_id": rid, "canal": canal, "fecha": f.isoformat(),
            "tipo": tipo, "score": round(abs(desv) / 10 + racha / 10, 3), "metrica": metrica, "ventas": p["ventas"],
            "ventas_esperadas": p["ventas_esperadas"], "tickets": p["tickets"],
            "tickets_esperados": p["tickets_esperados"], "desviacion_pct": desv, "impacto_eur": impacto,
            "prioridad": nivel, "prioridad_puntos": puntos, "urgencia": urg,
            "confianza": "alta" if abs(desv) > 50 else "media",
            "estado": "continua" if racha > 1 else "repetida" if previas else "nueva",
            "motivos": [{"regla": r, "descartado": True, "texto": t} for r, t in COMPROBADO],
            "explicacion": larga, "explicacion_corta": corta, "recomendacion": REVISAR[canal, tipo],
            "desglose_prioridad": partes, "canales_afectados": otros, "dias_seguidos": racha,
            "contexto": "Este local ya venía algo por debajo de lo habitual en las últimas semanas."
            if (rid, canal) == ("R901", "domicilio") else None})
    return out


def ejemplos() -> dict[str, dict | list]:
    ser = series()
    al = sorted(alertas(ser), key=lambda a: (-a["prioridad_puntos"], a["alerta_id"]))
    hoy = HOY.isoformat()
    del_dia = [a for a in al if a["fecha"] == hoy]
    rest = [{"restaurante_id": r, "marca": "Burger King", "comunidad": com, "provincia": prov, "tipologia": tip,
             "tamano": tam, "ubicacion": ubi, "canales": list(can)} for r, com, prov, tip, tam, ubi, can in LOCALES]
    primera = del_dia[0]
    suyas = sorted((a for a in al if a["restaurante_id"] == "R901"), key=lambda a: a["fecha"], reverse=True)
    puntos = ser["R901", "domicilio"]
    return {
        "restaurantes": rest,
        "alertas": al,
        "series": [{"restaurante_id": r, "canal": c, "puntos": p} for (r, c), p in ser.items()],
        "estado": {"servidor": True, "ia": False, "proveedor": None, "modelo": None, "dia_simulado": hoy,
                   "primera_fecha": DIAS[0].isoformat(), "ultima_fecha": hoy, "sinteticos": True},
        "dia": {"dia_simulado": hoy,
                "resumen": {"alertas": len(del_dia), "alertas_altas": sum(a["prioridad"] == "alta" for a in del_dia),
                            "eur_por_debajo": round(sum(a["impacto_eur"] for a in del_dia if a["impacto_eur"] < 0), 2),
                            "eur_por_encima": round(sum(a["impacto_eur"] for a in del_dia if a["impacto_eur"] > 0), 2),
                            "restaurantes_revisados": len(rest),
                            "restaurantes_con_alerta": len({a["restaurante_id"] for a in del_dia})},
                "alertas": del_dia,
                "avisos_red": [{"ambito": "Galicia", "canal": "domicilio", "tipo": "caida", "restaurantes": 14,
                                "texto": "14 restaurantes de Galicia bajan a la vez en domicilio: parece algo compartido, "
                                         "no un problema de un local."}],
                # Forma de un patrón en varios locales. Con 5 locales no sale ninguno de verdad: este es solo de muestra
                "grupos": [{"grupo_id": "20260930-domicilio-caida-clientes-comunidad-galicia", "canal": "domicilio",
                            "tipo": "caida", "motivo": "clientes", "ambito_tipo": "comunidad", "ambito": "galicia",
                            "ambito_texto": "de Galicia", "locales": 9, "comparables": 26, "parte_pct": 34.6,
                            "esperados_por_azar": 1.3, "probabilidad_azar": 2.1e-05, "eur_conjunto": -4120.5,
                            "pct_medio": -31.8, "dias": 2, "locales_hoy": 9, "crece": True, "puntos": 54.3,
                            "cuadrante": "pequeno_muchos", "restaurantes": ["R904"],
                            "por_local": [{"restaurante_id": "R904", "eur": -4120.5, "dias": 2}],
                            "alertas": ["R904-domicilio-20260930"],
                            "texto": "Domicilio cae en 9 locales de Galicia (35 % de los comparables), con menos clientes, "
                                     "en los últimos 2 días. Patrón parecido, posible origen común.",
                            "recomendacion": "Conviene revisar si la plataforma de reparto, la zona de entrega o los tiempos "
                                             "funcionaron con normalidad. Es una hipótesis: puede haber causas distintas en cada local."}]},
        "historico": {"dia_simulado": hoy, "total": len(al), "pagina": 1, "por_pagina": 10, "alertas": al[:10]},
        "serie": {"dia_simulado": hoy, "restaurante_id": "R901", "canal": "domicilio", "puntos": puntos},
        "red": {"dia_simulado": hoy, **resumen_red(
            [{**p, "restaurante_id": r} for (r, _), ps in ser.items() for p in ps], al,
            (HOY - timedelta(days=27)).isoformat(), hoy)},
        "restaurante": {"dia_simulado": hoy, "restaurante": rest[0], "ultimas_alertas": suyas},
        "copilot": {"dia_simulado": hoy,
                    "texto": f"Empieza por {primera['restaurante_id']}. {primera['explicacion_corta']} {primera['recomendacion']}",
                    "origen": "plantilla", "aviso": "IA no disponible; se muestra la respuesta estándar.",
                    "herramientas": [{"nombre": "buscar_alertas", "argumentos": {"fecha": hoy, "prioridad": "alta"}},
                                     {"nombre": "serie_restaurante", "argumentos": {"restaurante": "R901", "canal": "domicilio"}}],
                    "tarjetas": del_dia[:2],
                    "grafico": {"tipo": "linea", "titulo": "R901, domicilio: ventas y lo habitual", "unidad": "€",
                                "etiquetas": [p["fecha"] for p in puntos[-14:]],
                                "series": [{"nombre": "Ventas", "valores": [p["ventas"] for p in puntos[-14:]]},
                                           {"nombre": "Habitual", "valores": [p["ventas_esperadas"] for p in puntos[-14:]]}]}},
        "cambios": CAMBIOS,
        "feedback": {"guardado": True},
        "error": {"error": "Faltan las alertas precalculadas.", "que_hacer": "Ejecuta `vigia -c config/rbe.yaml hoy`."},
    }


def texto(obj) -> str:
    if isinstance(obj, list):                # un elemento por línea: se lee y se compara bien en los PR
        return "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in obj) + "\n]\n"
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    for nombre, obj in ejemplos().items():
        (AQUI / f"{nombre}.json").write_text(texto(obj), encoding="utf-8")
    print(f"Ejemplos en {AQUI}")
