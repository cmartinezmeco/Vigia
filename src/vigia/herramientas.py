"""Herramientas de datos del chatbot: las únicas vías por las que el chat consulta los datos.

El modelo elige la herramienta y sus parámetros; las cifras las calcula este módulo. No hay SQL ni ejecución de
código, los parámetros son cerrados y hay un máximo de filas. Todo se corta en el día simulado: nada posterior se lee.

    h = Herramientas(Fuente.desde_ejemplos("tests/fixtures"), dia="2026-09-30")
    h.ejecutar("buscar_alertas", {"canal": "domicilio", "limite": 3})
    esquemas()                       # definiciones para el modelo (formato de funciones de OpenAI y Azure OpenAI)
    respaldo(resultado)              # textos con los que comprobar las cifras de la respuesta

Cada resultado: herramienta, argumentos, aviso (null si todo va bien), datos, texto, fuentes, tarjetas y grafico.
Una petición imposible no da error: devuelve un aviso que el chat puede contar.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable

from .contrato import CANALES, NIVELES, TIPOS

MAX_FILAS = 20
MAX_DIAS = 180
CANAL_TXT = {"sala": "sala", "domicilio": "domicilio", "autoking": "autoking"}
ESCALA = "Los importes están escalados por restaurante: entre locales distintos, compara los porcentajes."

TERMINOS = {
    "lo_habitual": ("Lo habitual", "Lo que ese restaurante y canal suele vender ese día de la semana, según su propio pasado y cómo va el resto de restaurantes."),
    "caida": ("Caída", "Un día claramente por debajo de lo habitual sin que el calendario ni la red lo expliquen."),
    "subida": ("Subida", "Un día claramente por encima de lo habitual sin que el calendario ni la red lo expliquen."),
    "impacto": ("Impacto", "Las ventas de ese día menos las habituales. En una subida solo de clientes puede ser negativo."),
    "prioridad": ("Prioridad", "De 0 a 100: combina los euros, lo rara que es la desviación para ese local y la urgencia."),
    "urgencia": ("Urgencia", "Sube si lleva varios días, afecta a varios canales o se ha repetido hace poco."),
    "seguridad": ("Seguridad de la alerta", "Cuánto se aleja de lo que ese local suele variar. No es lo mismo que la prioridad."),
    "dia_compartido": ("Día compartido", "Muchos restaurantes se desvían a la vez: se avisa de la red, no es un problema de un local."),
    "dia_explicado": ("Día con explicación", "Festivo, víspera, fecha especial, apertura, cierre o reforma: no cuenta como anomalía."),
    "ticket_medio": ("Ticket medio", "Ventas entre número de tickets: lo que gasta de media cada cliente."),
    "autoking": ("Autoking", "Las ventas para llevar en coche, sin bajarse."),
}


# ------------------------------------------------------------------------------------------------ datos
@dataclass
class Fuente:
    """Los datos que ven las herramientas, con la forma del contrato.

    `calendario` es opcional: provincia -> fecha -> motivo («Festivo nacional») o "" si es un día normal.
    """
    alertas: list[dict]
    restaurantes: list[dict]
    series: dict[tuple[str, str], list[dict]]
    calendario: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def desde_ejemplos(cls, carpeta: str | Path) -> Fuente:
        def leer(n: str) -> list:
            return json.loads((Path(carpeta) / f"{n}.json").read_text(encoding="utf-8"))
        return cls(leer("alertas"), leer("restaurantes"),
                   {(s["restaurante_id"], s["canal"]): s["puntos"] for s in leer("series")})

    @property
    def ultima_fecha(self) -> str:
        return max(p["fecha"] for ps in self.series.values() for p in ps)


# ------------------------------------------------------------------------------------------------ definiciones
_FECHA = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "AAAA-MM-DD"}
_CANAL = {"type": "string", "enum": list(CANALES)}
_REST = {"type": "string", "pattern": r"^[Rr]\d{3}$", "description": "Identificador, por ejemplo R045"}
_LUGAR = {"type": "string", "maxLength": 40}
_DIAS = {"type": "integer", "minimum": 1, "maximum": MAX_DIAS, "description": "Días hasta el día simulado"}
_LIM = {"type": "integer", "minimum": 1, "maximum": MAX_FILAS}

DEFINICIONES: dict[str, dict] = {
    "resumen_dia": {"descripcion": "Cifras y alertas principales de un día. Úsala para «¿qué miro primero?».",
                    "parametros": {"fecha": _FECHA}},
    "buscar_alertas": {"descripcion": "Alertas que cumplen unos filtros, de más a menos prioridad. Sin fechas, los últimos 28 días.",
                       "parametros": {"desde": _FECHA, "hasta": _FECHA, "restaurante": _REST, "canal": _CANAL,
                                      "comunidad": _LUGAR, "provincia": _LUGAR, "tipo": {"type": "string", "enum": list(TIPOS)},
                                      "prioridad": {"type": "string", "enum": list(NIVELES)}, "limite": _LIM}},
    "detalle_alerta": {"descripcion": "Todo lo que se sabe de una alerta.",
                       "parametros": {"alerta_id": {"type": "string", "maxLength": 40, "description": "Por ejemplo R045-sala-20260930"}},
                       "obligatorios": ["alerta_id"]},
    "serie_restaurante": {"descripcion": "Evolución de un restaurante y canal frente a lo habitual.",
                          "parametros": {"restaurante": _REST, "canal": _CANAL, "dias": _DIAS,
                                         "metrica": {"type": "string", "enum": ["ventas", "tickets"]}},
                          "obligatorios": ["restaurante", "canal"]},
    "comparar_restaurantes": {"descripcion": "Compara de 2 a 5 restaurantes en un canal, en % sobre lo habitual.",
                              "parametros": {"restaurantes": {"type": "array", "items": _REST, "minItems": 2, "maxItems": 5},
                                             "canal": _CANAL, "dias": _DIAS},
                              "obligatorios": ["restaurantes", "canal"]},
    "comparar_canales": {"descripcion": "Compara los canales de un restaurante frente a lo habitual.",
                         "parametros": {"restaurante": _REST, "dias": _DIAS}, "obligatorios": ["restaurante"]},
    "ranking": {"descripcion": "Dónde se concentran las alertas: por restaurante, provincia, comunidad o canal.",
                "parametros": {"agrupar": {"type": "string", "enum": ["restaurante", "provincia", "comunidad", "canal"]},
                               "por": {"type": "string", "enum": ["alertas", "perdido", "ganado"],
                                       "description": "Número de alertas, euros por debajo o euros por encima de lo habitual"},
                               "tipo": {"type": "string", "enum": list(TIPOS)}, "canal": _CANAL, "dias": _DIAS, "limite": _LIM},
                "obligatorios": ["agrupar", "por"]},
    "estado_calendario": {"descripcion": "Si un día tiene explicación de calendario en una provincia.",
                          "parametros": {"fecha": _FECHA, "provincia": _LUGAR}, "obligatorios": ["provincia"]},
    "definir_termino": {"descripcion": "Qué significa un término de Vigía, en lenguaje de negocio.",
                        "parametros": {"termino": {"type": "string", "enum": list(TERMINOS)}}, "obligatorios": ["termino"]},
}


def esquemas() -> list[dict]:
    """Definiciones de las herramientas en el formato de funciones de OpenAI y Azure OpenAI."""
    return [{"type": "function", "function": {
        "name": n, "description": d["descripcion"],
        "parameters": {"type": "object", "properties": d["parametros"], "required": d.get("obligatorios", []),
                       "additionalProperties": False}}} for n, d in DEFINICIONES.items()]


def respaldo(resultado: dict) -> list[str]:
    """Textos que respaldan las cifras de una respuesta (para genai.cifras_no_respaldadas)."""
    return [resultado["texto"], *resultado["fuentes"], json.dumps(resultado["datos"], ensure_ascii=False)]


class Aviso(Exception):
    """Petición que no se puede atender; su texto es lo que se le cuenta a la persona."""


# ------------------------------------------------------------------------------------------------ utilidades
def _norm(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _miles(v: float) -> str:
    return f"{abs(v):,.0f}".replace(",", ".")


def eur(v: float) -> str:
    return f"{'−' if round(v) < 0 else ''}{_miles(v)} €"


def pct(v: float) -> str:
    r = round(v, 1)
    return f"{'−' if r < 0 else '+' if r > 0 else ''}{abs(r):.1f} %".replace(".", ",")


def dia_txt(iso: str) -> str:
    return f"{iso[8:]}/{iso[5:7]}/{iso[:4]}"


def _n(k: int, uno: str, varios: str) -> str:
    return f"{k} {uno if k == 1 else varios}"


def _validar(v: Any, e: dict, nombre: str) -> None:
    tipo = {"string": str, "integer": int, "array": list}[e["type"]]
    if not isinstance(v, tipo) or isinstance(v, bool):
        raise Aviso(f"El dato «{nombre}» no tiene el formato esperado.")
    if "enum" in e and v not in e["enum"]:
        raise Aviso(f"«{v}» no vale para «{nombre}». Opciones: {', '.join(e['enum'])}.")
    if e["type"] == "string":
        if len(v) > e.get("maxLength", 200) or ("pattern" in e and not re.search(e["pattern"], v)):
            raise Aviso(f"«{v[:40]}» no vale para «{nombre}». {e.get('description', '')}".strip())
        if e is _FECHA:
            try:
                date.fromisoformat(v)
            except ValueError:
                raise Aviso(f"«{v}» no es una fecha que exista.") from None
    if e["type"] == "integer" and not e["minimum"] <= v <= e["maximum"]:
        raise Aviso(f"«{nombre}» tiene que estar entre {e['minimum']} y {e['maximum']}.")
    if e["type"] == "array":
        if not e["minItems"] <= len(v) <= e["maxItems"]:
            raise Aviso(f"«{nombre}» admite de {e['minItems']} a {e['maxItems']} elementos.")
        for x in v:
            _validar(x, e["items"], nombre)


# ------------------------------------------------------------------------------------------------ herramientas
class Herramientas:
    def __init__(self, fuente: Fuente, dia: str | None = None) -> None:
        self.dia = date.fromisoformat(dia or fuente.ultima_fecha).isoformat()
        # Lo posterior al día simulado no llega a entrar: ninguna herramienta lo puede devolver
        self._alertas = [a for a in fuente.alertas if a["fecha"] <= self.dia]
        self._series = {k: [p for p in ps if p["fecha"] <= self.dia] for k, ps in fuente.series.items()}
        self._rest = {r["restaurante_id"]: r for r in fuente.restaurantes}
        self._cal = {_norm(p): {f: m for f, m in d.items() if f <= self.dia} for p, d in fuente.calendario.items()}
        fechas = [p["fecha"] for ps in self._series.values() for p in ps]
        self.primera = min(fechas) if fechas else self.dia

    def ejecutar(self, nombre: str, argumentos: dict | None = None) -> dict:
        """Ejecuta una herramienta. Nunca lanza por una petición mal hecha: lo cuenta en `aviso`."""
        args = {} if argumentos is None else argumentos
        base = {"herramienta": nombre, "argumentos": args, "aviso": None, "datos": {}, "texto": "", "fuentes": [],
                "tarjetas": [], "grafico": None}
        try:
            d = DEFINICIONES.get(nombre) if isinstance(nombre, str) else None
            if d is None:
                raise Aviso("No tengo esa herramienta.")
            if not isinstance(args, dict):
                raise Aviso("Los parámetros no tienen el formato esperado.")
            args = {k: v for k, v in args.items() if v is not None}      # el modelo a veces manda null en lo opcional
            for k in args:
                if k not in d["parametros"]:
                    raise Aviso(f"«{k}» no es un parámetro de {nombre}.")
            for k in d.get("obligatorios", []):
                if k not in args:
                    raise Aviso(f"Falta «{k}».")
            for k, v in args.items():
                _validar(v, d["parametros"][k], k)
            f: Callable[..., dict] = getattr(self, f"_{nombre}")
            return {**base, "argumentos": args, **f(**args)}
        except Aviso as a:
            return {**base, "aviso": str(a), "texto": str(a)}

    # ---- resolver lo que se pide
    def _fecha(self, f: str | None) -> str:
        f = f or self.dia
        if f > self.dia:
            raise Aviso(f"El {dia_txt(f)} es posterior al día que se está mirando ({dia_txt(self.dia)}): aún no hay datos.")
        if f < self.primera:
            raise Aviso(f"No hay datos del {dia_txt(f)}: empiezan el {dia_txt(self.primera)}.")
        return f

    def _restaurante(self, rid: str) -> dict:
        r = self._rest.get(rid.upper())
        if r is None:
            raise Aviso(f"No existe el restaurante {rid.upper()}.")
        return r

    def _lugar(self, texto: str, campo: str) -> str:
        valores = {_norm(r[campo]): r[campo] for r in self._rest.values() if r[campo]}
        v = valores.get(_norm(texto))
        if v is None:
            cerca = [x for k, x in valores.items() if _norm(texto) and (_norm(texto) in k or k in _norm(texto))]
            raise Aviso(f"No hay restaurantes en «{texto}»." + (f" ¿Quizá {', '.join(sorted(cerca)[:3])}?" if cerca else ""))
        return v

    def _puntos(self, rid: str, canal: str, dias: int) -> list[dict]:
        if (rid, canal) not in self._series:
            hay = [c for c in CANALES if (rid, c) in self._series]
            raise Aviso(f"{rid} no tiene {CANAL_TXT[canal]}." + (f" Sus canales: {', '.join(hay)}." if hay else ""))
        ini = (date.fromisoformat(self.dia) - timedelta(days=dias - 1)).isoformat()
        ps = [p for p in self._series[rid, canal] if p["fecha"] >= ini]
        if not ps:
            raise Aviso(f"{rid} no tiene datos de {CANAL_TXT[canal]} en los últimos {dias} días.")
        return ps

    def _frente(self, ps: list[dict], metrica: str = "ventas") -> dict | None:
        """Real y habitual de los días que se evalúan y tienen dato en ambos."""
        ok = [p for p in ps if p["evaluable"] and p[metrica] is not None and p[f"{metrica}_esperadas" if metrica == "ventas" else "tickets_esperados"]]
        esp = sum(p["ventas_esperadas" if metrica == "ventas" else "tickets_esperados"] for p in ok)
        if not esp:
            return None
        real = sum(p[metrica] for p in ok)
        return {"dias": len(ok), "real": round(real, 2), "habitual": round(esp, 2), "diferencia": round(real - esp, 2),
                "desviacion_pct": round((real / esp - 1) * 100, 1)}

    def _filtrar(self, desde: str, hasta: str, restaurante: str | None = None, canal: str | None = None, comunidad: str | None = None,
                 provincia: str | None = None, tipo: str | None = None, prioridad: str | None = None) -> list[dict]:
        rid = self._restaurante(restaurante)["restaurante_id"] if restaurante else None
        com = self._lugar(comunidad, "comunidad") if comunidad else None
        pro = self._lugar(provincia, "provincia") if provincia else None
        out = []
        for a in self._alertas:
            r = self._rest.get(a["restaurante_id"], {})
            if (desde <= a["fecha"] <= hasta and (not rid or a["restaurante_id"] == rid) and (not canal or a["canal"] == canal)
                    and (not com or r.get("comunidad") == com) and (not pro or r.get("provincia") == pro)
                    and (not tipo or a["tipo"] == tipo) and (not prioridad or a["prioridad"] == prioridad)):
                out.append(a)
        return sorted(out, key=lambda a: (-a["prioridad_puntos"], a["alerta_id"]))

    @staticmethod
    def _corta(a: dict) -> dict:
        return {k: a[k] for k in ("alerta_id", "restaurante_id", "canal", "fecha", "tipo", "desviacion_pct", "impacto_eur",
                                  "prioridad", "prioridad_puntos", "explicacion_corta")}

    @staticmethod
    def _linea(a: dict) -> str:
        return f"{a['restaurante_id']}, {CANAL_TXT[a['canal']]}, {dia_txt(a['fecha'])}: {pct(a['desviacion_pct'])}, {eur(a['impacto_eur'])} (prioridad {a['prioridad']})"

    # ---- herramientas
    def _resumen_dia(self, fecha: str | None = None) -> dict:
        f = self._fecha(fecha)
        al = self._filtrar(f, f)
        revisados = len({r for (r, _), ps in self._series.items() for p in ps if p["fecha"] == f and p["ventas"] is not None})
        d = {"fecha": f, "alertas": len(al), "alertas_altas": sum(a["prioridad"] == "alta" for a in al),
             "eur_por_debajo": round(sum(min(0, a["impacto_eur"]) for a in al), 2),
             "eur_por_encima": round(sum(max(0, a["impacto_eur"]) for a in al), 2), "restaurantes_revisados": revisados,
             "restaurantes_con_alerta": len({a["restaurante_id"] for a in al}), "principales": [self._corta(a) for a in al[:5]]}
        if al:
            t = (f"El {dia_txt(f)} hay {_n(len(al), 'alerta', 'alertas')} en {_n(d['restaurantes_con_alerta'], 'restaurante', 'restaurantes')}, "
                 f"{d['alertas_altas']} de prioridad alta. Suman {eur(d['eur_por_debajo'])} por debajo de lo habitual y {eur(d['eur_por_encima'])} por encima. "
                 f"Para empezar: {self._linea(al[0])}. {al[0]['recomendacion']}")
        else:
            t = f"El {dia_txt(f)} no hay alertas en los {revisados} restaurantes revisados."
        return {"datos": d, "texto": t, "fuentes": [f"Alertas del {dia_txt(f)}"], "tarjetas": al[:5]}

    def _buscar_alertas(self, desde: str | None = None, hasta: str | None = None, limite: int = 10, **filtros: str) -> dict:
        b = self._fecha(hasta)
        if desde and desde > b:
            raise Aviso("La fecha de inicio es posterior a la de fin.")
        a = max(self.primera, desde or (date.fromisoformat(b) - timedelta(days=27)).isoformat())
        al = self._filtrar(a, b, **filtros)
        d = {"desde": a, "hasta": b, "total": len(al), "mostradas": min(limite, len(al)),
             "impacto_eur": round(sum(x["impacto_eur"] for x in al), 2), "alertas": [self._corta(x) for x in al[:limite]]}
        periodo = f"del {dia_txt(a)} al {dia_txt(b)}"
        if not al:
            return {"datos": d, "texto": f"No hay alertas con esos filtros {periodo}.", "fuentes": [f"Alertas {periodo}"]}
        t = f"Hay {_n(len(al), 'alerta', 'alertas')} {periodo}" + (f"; se muestran {limite}" if len(al) > limite else "") + ":\n" + "\n".join(
            f"- {self._linea(x)}" for x in al[:limite])
        return {"datos": d, "texto": t, "fuentes": [f"Alertas {periodo}", *([ESCALA] if len({x["restaurante_id"] for x in al}) > 1 else [])],
                "tarjetas": al[:limite]}

    def _detalle_alerta(self, alerta_id: str) -> dict:
        a = next((x for x in self._alertas if x["alerta_id"].lower() == alerta_id.lower()), None)
        if a is None:
            raise Aviso(f"No encuentro la alerta «{alerta_id}» hasta el {dia_txt(self.dia)}.")
        r = self._rest.get(a["restaurante_id"], {})
        t = (f"{a['restaurante_id']}, {CANAL_TXT[a['canal']]}, {dia_txt(a['fecha'])}. {a['explicacion']} "
             f"Ventas: {eur(a['ventas'])} frente a {eur(a['ventas_esperadas'])} habituales. "
             f"Tickets: {_miles(a['tickets'])} frente a {_miles(a['tickets_esperados'])}. Qué revisar: {a['recomendacion']}")
        g = self._grafico(a["restaurante_id"], a["canal"], 28, "ventas") if (a["restaurante_id"], a["canal"]) in self._series else None
        return {"datos": {**a, "provincia": r.get("provincia"), "comunidad": r.get("comunidad")}, "texto": t,
                "fuentes": [f"Alerta {a['alerta_id']}", *(m["texto"] for m in a["motivos"])], "tarjetas": [a], "grafico": g}

    def _grafico(self, rid: str, canal: str, dias: int, metrica: str) -> dict:
        ps = self._puntos(rid, canal, dias)
        esp = "ventas_esperadas" if metrica == "ventas" else "tickets_esperados"
        return {"tipo": "linea", "titulo": f"{rid}, {CANAL_TXT[canal]}: {metrica} y lo habitual", "unidad": "€" if metrica == "ventas" else "tickets",
                "etiquetas": [p["fecha"] for p in ps], "series": [{"nombre": metrica.capitalize(), "valores": [p[metrica] for p in ps]},
                                                                  {"nombre": "Lo habitual", "valores": [p[esp] for p in ps]}]}

    def _serie_restaurante(self, restaurante: str, canal: str, dias: int = 28, metrica: str = "ventas") -> dict:
        rid = self._restaurante(restaurante)["restaurante_id"]
        ps = self._puntos(rid, canal, dias)
        fr = self._frente(ps, metrica)
        al = [a for a in self._alertas if a["restaurante_id"] == rid and a["canal"] == canal and a["fecha"] >= ps[0]["fecha"]]
        periodo = f"del {dia_txt(ps[0]['fecha'])} al {dia_txt(ps[-1]['fecha'])}"
        d = {"restaurante_id": rid, "canal": canal, "metrica": metrica, "desde": ps[0]["fecha"], "hasta": ps[-1]["fecha"],
             "resumen": fr, "dias_sin_ventas": sum(p["ventas"] is None for p in ps),
             "dias_con_explicacion": [{"fecha": p["fecha"], "motivo": p["motivo_exclusion"]} for p in ps if not p["evaluable"]][:MAX_FILAS],
             "alertas": len(al)}
        if fr is None:
            raise Aviso(f"No hay días comparables de {rid} en {CANAL_TXT[canal]} {periodo}.")
        real, hab = (eur(fr["real"]), eur(fr["habitual"])) if metrica == "ventas" else (f"{_miles(fr['real'])} tickets", f"{_miles(fr['habitual'])}")
        t = (f"{rid}, {CANAL_TXT[canal]}, {periodo}: {real} frente a {hab} habituales, {pct(fr['desviacion_pct'])} "
             f"en {_n(fr['dias'], 'día comparable', 'días comparables')}. {_n(len(al), 'alerta', 'alertas')} en el periodo.")
        return {"datos": d, "texto": t, "fuentes": [f"Serie de {rid}, {CANAL_TXT[canal]}, {periodo}"], "grafico": self._grafico(rid, canal, dias, metrica),
                "tarjetas": sorted(al, key=lambda a: a["fecha"], reverse=True)[:5]}

    def _barras(self, titulo: str, filas: list[tuple[str, float]], unidad: str = "%") -> dict:
        return {"tipo": "barras", "titulo": titulo, "unidad": unidad, "etiquetas": [k for k, _ in filas],
                "series": [{"nombre": titulo, "valores": [v for _, v in filas]}]}

    def _comparar_restaurantes(self, restaurantes: list[str], canal: str, dias: int = 28) -> dict:
        ids = list(dict.fromkeys(self._restaurante(r)["restaurante_id"] for r in restaurantes))
        if len(ids) < 2:
            raise Aviso("Hacen falta al menos dos restaurantes distintos.")
        filas, sin = [], []
        for rid in ids:
            fr = self._frente(self._puntos(rid, canal, dias)) if (rid, canal) in self._series else None
            if fr is None:
                sin.append(rid)
            else:
                filas.append({"restaurante_id": rid, "provincia": self._rest[rid]["provincia"], "dias": fr["dias"], "desviacion_pct": fr["desviacion_pct"]})
        if not filas:
            raise Aviso(f"Ninguno de esos restaurantes tiene datos comparables de {CANAL_TXT[canal]}.")
        filas.sort(key=lambda x: x["desviacion_pct"])
        t = f"{CANAL_TXT[canal].capitalize()}, últimos {dias} días frente a lo habitual de cada uno: " + "; ".join(
            f"{x['restaurante_id']} {pct(x['desviacion_pct'])}" for x in filas) + "." + (f" Sin datos: {', '.join(sin)}." if sin else "")
        return {"datos": {"canal": canal, "dias": dias, "filas": filas, "sin_datos": sin}, "texto": t, "fuentes": ["Series de " + ", ".join(ids), ESCALA],
                "grafico": self._barras("Diferencia con lo habitual", [(x["restaurante_id"], x["desviacion_pct"]) for x in filas])}

    def _comparar_canales(self, restaurante: str, dias: int = 28) -> dict:
        rid = self._restaurante(restaurante)["restaurante_id"]
        filas = []
        for c in CANALES:
            fr = self._frente(self._puntos(rid, c, dias)) if (rid, c) in self._series else None
            if fr:
                filas.append({"canal": c, **fr})
        if not filas:
            raise Aviso(f"{rid} no tiene datos comparables en los últimos {dias} días.")
        t = f"{rid}, últimos {dias} días: " + "; ".join(
            f"{CANAL_TXT[x['canal']]} {pct(x['desviacion_pct'])} ({eur(x['diferencia'])})" for x in filas) + " frente a lo habitual."
        return {"datos": {"restaurante_id": rid, "dias": dias, "filas": filas}, "texto": t, "fuentes": [f"Series de {rid}"],
                "grafico": self._barras("Diferencia con lo habitual", [(CANAL_TXT[x["canal"]].capitalize(), x["desviacion_pct"]) for x in filas])}

    def _ranking(self, agrupar: str, por: str, tipo: str | None = None, canal: str | None = None, dias: int = 28, limite: int = 10) -> dict:
        ini = max(self.primera, (date.fromisoformat(self.dia) - timedelta(days=dias - 1)).isoformat())
        al = self._filtrar(ini, self.dia, canal=canal, tipo=tipo)
        g: dict[str, dict] = defaultdict(lambda: {"alertas": 0, "perdido": 0.0, "ganado": 0.0, "locales": set()})
        for a in al:
            r = self._rest.get(a["restaurante_id"], {})
            k = a["restaurante_id"] if agrupar == "restaurante" else a["canal"] if agrupar == "canal" else r.get(agrupar) or "sin ubicación"
            g[k]["alertas"] += 1
            g[k]["perdido"] += min(0, a["impacto_eur"])
            g[k]["ganado"] += max(0, a["impacto_eur"])
            g[k]["locales"].add(a["restaurante_id"])
        filas = [{"grupo": k, "alertas": v["alertas"], "perdido": round(v["perdido"], 2), "ganado": round(v["ganado"], 2), "locales": len(v["locales"])}
                 for k, v in g.items() if por == "alertas" or v[por]]
        filas.sort(key=lambda x: (x["perdido"] if por == "perdido" else -x[por], x["grupo"]))
        total, filas = len(filas), filas[:limite]
        if not filas:
            raise Aviso(f"No hay nada que ordenar entre el {dia_txt(ini)} y el {dia_txt(self.dia)} con esos filtros.")
        dato = (lambda x: _n(x["alertas"], "alerta", "alertas")) if por == "alertas" else (lambda x: eur(x[por]))
        t = f"Del {dia_txt(ini)} al {dia_txt(self.dia)}, por {agrupar}: " + "; ".join(f"{i}. {x['grupo']}, {dato(x)}" for i, x in enumerate(filas, 1)) + "."
        return {"datos": {"agrupar": agrupar, "por": por, "desde": ini, "hasta": self.dia, "total_grupos": total, "filas": filas}, "texto": t,
                "fuentes": [f"Alertas del {dia_txt(ini)} al {dia_txt(self.dia)}", *([ESCALA] if por != "alertas" else [])],
                "grafico": self._barras({"alertas": "Alertas", "perdido": "Por debajo de lo habitual", "ganado": "Por encima de lo habitual"}[por],
                                        [(x["grupo"], x[por]) for x in filas], "alertas" if por == "alertas" else "€")}

    def _estado_calendario(self, provincia: str, fecha: str | None = None) -> dict:
        f, pro = self._fecha(fecha), self._lugar(provincia, "provincia")
        motivo = self._cal.get(_norm(pro), {}).get(f)
        if motivo is None:                       # sin calendario cargado: lo que digan las series de esa provincia
            ids = {i for i, r in self._rest.items() if r["provincia"] == pro}
            ps = [p for (i, _), serie in self._series.items() if i in ids for p in serie if p["fecha"] == f and p["ventas"] is not None]
            if not ps:
                raise Aviso(f"No hay datos de calendario de {pro} para el {dia_txt(f)}.")
            motivos = [p["motivo_exclusion"] for p in ps]
            # solo si todos lo comparten es del calendario; si es de uno, será apertura, reforma o canal pequeño
            motivo = motivos[0] if motivos[0] and len(set(motivos)) == 1 else ""
        t = f"El {dia_txt(f)} en {pro}: {motivo}. Ese día no cuenta como anomalía." if motivo else f"El {dia_txt(f)} es un día normal en {pro}: el calendario no lo explica."
        return {"datos": {"fecha": f, "provincia": pro, "motivo": motivo or None, "explicado": bool(motivo)}, "texto": t, "fuentes": [f"Calendario de {pro}"]}

    def _definir_termino(self, termino: str) -> dict:
        n, t = TERMINOS[termino]
        return {"datos": {"termino": n, "definicion": t}, "texto": f"{n}: {t}", "fuentes": ["Diccionario de Vigía"]}
