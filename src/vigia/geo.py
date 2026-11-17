"""Coordenadas aproximadas de provincias y ciudades (España, Portugal, Italia) para situar restaurantes en el mapa.

Son las de la capital o ciudad principal: sirven para dibujar, no para medir distancias. Si el maestro de
restaurantes trae latitud y longitud (columnas `lat`, `lon`), se usan esas y esta tabla no interviene.
"""
from __future__ import annotations

import math
import unicodedata

LUGARES = {
    # España
    "a coruna": (43.37, -8.40), "alava": (42.85, -2.67), "albacete": (38.99, -1.86), "alicante": (38.35, -0.48),
    "almeria": (36.84, -2.46), "asturias": (43.36, -5.85), "avila": (40.66, -4.70), "badajoz": (38.88, -6.97),
    "baleares": (39.57, 2.65), "barcelona": (41.39, 2.17), "bilbao": (43.26, -2.93), "burgos": (42.34, -3.70),
    "caceres": (39.48, -6.37), "cadiz": (36.53, -6.29), "cantabria": (43.46, -3.80), "castellon": (39.99, -0.04),
    "ciudad real": (38.99, -3.93), "cordoba": (37.89, -4.78), "cuenca": (40.07, -2.14), "girona": (41.98, 2.82),
    "granada": (37.18, -3.60), "guadalajara": (40.63, -3.17), "gipuzkoa": (43.32, -1.98), "huelva": (37.26, -6.95),
    "huesca": (42.14, -0.41), "jaen": (37.77, -3.79), "la rioja": (42.47, -2.45), "leon": (42.60, -5.57),
    "lleida": (41.62, 0.62), "lugo": (43.01, -7.56), "madrid": (40.42, -3.70), "malaga": (36.72, -4.42),
    "murcia": (37.99, -1.13), "navarra": (42.82, -1.64), "ourense": (42.34, -7.86), "palencia": (42.01, -4.53),
    "pontevedra": (42.43, -8.64), "salamanca": (40.97, -5.66), "segovia": (40.95, -4.12), "sevilla": (37.39, -5.98),
    "soria": (41.76, -2.47), "tarragona": (41.12, 1.25), "teruel": (40.34, -1.11), "toledo": (39.86, -4.02),
    "valencia": (39.47, -0.38), "valladolid": (41.65, -4.72), "zamora": (41.50, -5.75), "zaragoza": (41.65, -0.89),
    "ceuta": (35.89, -5.32), "melilla": (35.29, -2.94),
    # Portugal
    "lisboa": (38.72, -9.14), "porto": (41.15, -8.61), "faro": (37.02, -7.93), "braga": (41.55, -8.42),
    "coimbra": (40.21, -8.43), "aveiro": (40.64, -8.65), "setubal": (38.52, -8.89), "leiria": (39.74, -8.81),
    "evora": (38.57, -7.91), "viseu": (40.66, -7.91),
    # Italia
    "milano": (45.46, 9.19), "roma": (41.90, 12.50), "napoli": (40.85, 14.27), "torino": (45.07, 7.69),
    "bologna": (44.49, 11.34), "firenze": (43.77, 11.26), "venezia": (45.44, 12.32), "genova": (44.41, 8.93),
    "bari": (41.12, 16.87), "palermo": (38.12, 13.36), "catania": (37.50, 15.09), "verona": (45.44, 10.99),
    "padova": (45.41, 11.88), "cagliari": (39.22, 9.12),
}
ALIAS = {
    "la coruna": "a coruna", "coruna": "a coruna", "araba": "alava", "vitoria": "alava", "oviedo": "asturias",
    "illes balears": "baleares", "islas baleares": "baleares", "palma": "baleares", "vizcaya": "bilbao",
    "bizkaia": "bilbao", "santander": "cantabria", "castello": "castellon", "gerona": "girona",
    "guipuzcoa": "gipuzkoa", "san sebastian": "gipuzkoa", "donostia": "gipuzkoa", "rioja": "la rioja",
    "logrono": "la rioja", "lerida": "lleida", "pamplona": "navarra", "orense": "ourense", "vigo": "pontevedra",
    "alacant": "alicante", "lisbon": "lisboa", "oporto": "porto", "milan": "milano", "rome": "roma",
    "naples": "napoli", "napoles": "napoli", "turin": "torino", "florence": "firenze", "florencia": "firenze",
    "venice": "venezia", "venecia": "venezia", "genoa": "genova",
}
PAISES = {"ES": (40.2, -3.6), "PT": (39.6, -8.0), "IT": (42.8, 12.5)}


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", str(s).lower().strip()).encode("ascii", "ignore").decode()


def situar(provincia: str, pais: str, orden: int = 0) -> tuple[float, float] | None:
    """Latitud y longitud para un restaurante. `orden` separa los locales de una misma provincia en espiral."""
    k = _norm(provincia)
    base = LUGARES.get(ALIAS.get(k, k)) or PAISES.get(str(pais).upper())
    if base is None:
        return None
    r, ang = 0.27 * math.sqrt(orden), orden * 2.399963          # espiral de girasol: reparto uniforme
    return round(base[0] + r * math.sin(ang), 3), round(base[1] + r * math.cos(ang) / 0.76, 3)
