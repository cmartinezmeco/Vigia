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
    "cambio_nivel": ("Cambio de nivel", "Un local o canal que, desde un día concreto, vende a otro nivel y se queda ahí."),
    "cambio_tendencia": ("Cambio de tendencia", "Un local o canal que se va alejando de lo habitual poco a poco, semana a semana."),
    "movimiento_zona": ("Movimiento de zona", "Una comunidad entera por encima o por debajo de lo habitual varias semanas: es de la zona, no de un local."),
}
TIPOS_CAMBIO = {"cambio_nivel": "cambio de nivel", "cambio_tendencia": "cambio de tendencia", "movimiento_zona": "movimiento de zona"}
PLURAL_CAMBIO = {"cambio_nivel": "cambios de nivel", "cambio_tendencia": "cambios de tendencia", "movimiento_zona": "movimientos de zona"}


# ------------------------------------------------------------------------------------------------ datos
@dataclass
class Fuente:
    """Los datos que ven las herramientas, con la forma del contrato.

    `calendario` es opcional: provincia -> fecha -> motivo («Festivo nacional») o "" si es un día normal.
    `cambios` es opcional: los cambios de nivel, de tendencia y los movimientos de zona (tipos.py), con las columnas
    de tipos_alerta.csv y el nombre del lugar para leer (`lugar`).
    """
    alertas: list[dict]
    restaurantes: list[dict]
    series: dict[tuple[str, str], list[dict]]
    calendario: dict[str, dict[str, str]] = field(default_factory=dict)
    cambios: list[dict] = field(default_factory=list)
    grupos: dict[str, list[dict]] = field(default_factory=dict)      # fecha -> patrones en varios locales (grupos.py)
    avisos: list[dict] = field(default_factory=list)                 # días compartidos: avisos de red, con su fecha

    @classmethod
    def desde_ejemplos(cls, carpeta: str | Path) -> Fuente:
        def leer(n: str) -> list:
            ruta = Path(carpeta) / f"{n}.json"
            return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() or n != "cambios" else []
        dia = json.loads((Path(carpeta) / "dia.json").read_text(encoding="utf-8"))
        return cls(leer("alertas"), leer("restaurantes"),
                   {(s["restaurante_id"], s["canal"]): s["puntos"] for s in leer("series")}, cambios=leer("cambios"),
                   grupos={dia["dia_simulado"]: dia["grupos"]},
                   avisos=[{**a, "fecha": dia["dia_simulado"]} for a in dia["avisos_red"]])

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
_SEMANAS = {"type": "integer", "minimum": 1, "maximum": 12, "description": "Semanas hasta el día simulado"}
AGRUPAR_RED = {"red": "toda la red", "comunidad": "comunidad", "provincia": "provincia", "tipologia": "tipo de local",
               "restaurante": "restaurante"}
TIPOLOGIA = {"fs": "Edificio propio", "il": "Calle o centro comercial", "dr": "Drive", "fc": "Food court"}
ESTADOS_TAREA = {"pend": "pendiente", "curso": "en curso", "hecho": "hecha"}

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
    "buscar_cambios": {"descripcion": ("Cambios de nivel (vende a otro nivel desde un día), de tendencia (se aleja poco a poco) "
                                       "y movimientos de zona (una comunidad entera varias semanas). Sin fechas, los que siguen abiertos. "
                                       "Úsala para «¿qué zonas se mueven?», «¿qué locales llevan semanas cayendo?» o «¿desde cuándo cae…?»."),
                       "parametros": {"tipo": {"type": "string", "enum": list(TIPOS_CAMBIO)},
                                      "estado": {"type": "string", "enum": ["abiertos", "cerrados", "todos"],
                                                 "description": "Por defecto, abiertos; con fechas, todos"},
                                      "desde": _FECHA, "hasta": _FECHA, "restaurante": _REST, "canal": _CANAL,
                                      "comunidad": _LUGAR, "provincia": _LUGAR,
                                      "sentido": {"type": "string", "enum": list(TIPOS), "description": "caida o subida"},
                                      "limite": _LIM}},
    "estado_red": {"descripcion": ("Cómo va la red frente a lo habitual, semana a semana: toda la red o por comunidad, provincia, "
                                   "tipo de local o restaurante. Úsala para «¿cómo va la red?», «¿qué comunidad va peor?» o "
                                   "«¿cómo van los drive?»."),
                   "parametros": {"agrupar": {"type": "string", "enum": list(AGRUPAR_RED)}, "semanas": _SEMANAS, "canal": _CANAL,
                                  "orden": {"type": "string", "enum": ["peor", "mejor"], "description": "Primero los que van peor o mejor"},
                                  "limite": _LIM}},
    "patrones_dia": {"descripcion": ("Patrones en varios locales del día (alertas parecidas a la vez en una zona o un tipo de local) "
                                     "y lo que más dinero mueve ese día, patrones y alertas sueltas juntos."),
                     "parametros": {"fecha": _FECHA}},
    "dias_compartidos": {"descripcion": ("Días compartidos: muchos restaurantes de España o de una comunidad se desvían a la vez. "
                                         "Es un aviso de red, no una alerta de cada local. Sin fechas, los últimos 28 días."),
                         "parametros": {"desde": _FECHA, "hasta": _FECHA}},
    "mis_tareas": {"descripcion": "Las tareas de los planes aceptados en la app y en qué estado están.",
                   "parametros": {"estado": {"type": "string", "enum": list(ESTADOS_TAREA)}}},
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
    def __init__(self, fuente: Fuente, dia: str | None = None, tareas: list[dict] | None = None) -> None:
        self.dia = date.fromisoformat(dia or fuente.ultima_fecha).isoformat()
        self._grupos = {f: g for f, g in fuente.grupos.items() if f <= self.dia}
        self._avisos = [a for a in fuente.avisos if a["fecha"] <= self.dia]
        # Las tareas viven en el navegador: llegan con la pregunta (texto, estado y alerta)
        self._tareas = [t for t in (tareas or []) if isinstance(t, dict) and t.get("estado") in ESTADOS_TAREA][:200]
        # Lo posterior al día simulado no llega a entrar: ninguna herramienta lo puede devolver
        self._alertas = [a for a in fuente.alertas if a["fecha"] <= self.dia]
        self._series = {k: [p for p in ps if p["fecha"] <= self.dia] for k, ps in fuente.series.items()}
        self._rest = {r["restaurante_id"]: r for r in fuente.restaurantes}
        self._cal = {_norm(p): {f: m for f, m in d.items() if f <= self.dia} for p, d in fuente.calendario.items()}
        fechas = [p["fecha"] for ps in self._series.values() for p in ps]
        self.primera = min(fechas) if fechas else self.dia
        # Un cambio se conoce desde su aviso. Si sigue después del día que se mira, ese día estaba abierto y sus
        # cifras completas aún no se sabían: no se dan
        self._cambios = []
        for x in fuente.cambios:
            if x["fecha_aviso"] > self.dia:
                continue
            if x["fecha_fin"] > self.dia:
                x = {**x, "fecha_fin": self.dia, "estado": "abierta", "desviacion_pct": None, "impacto_eur": None,
                     "dias": (date.fromisoformat(self.dia) - date.fromisoformat(x["fecha_inicio"])).days + 1}
            self._cambios.append(x)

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

    @staticmethod
    def _linea_cambio(x: dict) -> str:
        cae = x["direccion"] == "caida"
        donde = (f"{x['lugar']} ({_n(x['locales'], 'local', 'locales')})" if x["ambito"] != "local"
                 else f"{x['restaurante_id']}, {CANAL_TXT.get(x['canal'], x['canal'])}")
        cifras = (f", {pct(x['desviacion_pct'])} frente a lo habitual, {eur(x['impacto_eur'])}"
                  if x["desviacion_pct"] is not None and x["impacto_eur"] is not None else "")
        fin = "sigue abierto" if x["estado"] == "abierta" else f"hasta el {dia_txt(x['fecha_fin'])}"
        return (f"{donde}: {TIPOS_CAMBIO[x['tipo_alerta']]}, {'cae' if cae else 'sube'} desde el {dia_txt(x['fecha_inicio'])} "
                f"({_n(x['dias'], 'día', 'días')}, {fin}){cifras}"
                + (". Es parte de un movimiento de su comunidad" if x.get("en_zona") else ""))

    def _buscar_cambios(self, tipo: str | None = None, estado: str | None = None, desde: str | None = None,
                        hasta: str | None = None, restaurante: str | None = None, canal: str | None = None,
                        comunidad: str | None = None, provincia: str | None = None, sentido: str | None = None,
                        limite: int = 10) -> dict:
        if not self._cambios:
            raise Aviso("No hay datos de cambios de nivel, de tendencia ni de zonas: hay que ejecutar vigia detectar.")
        b = self._fecha(hasta)
        a = self._fecha(desde) if desde else None
        if a and a > b:
            raise Aviso("La fecha de inicio es posterior a la de fin.")
        estado = estado or ("todos" if (desde or hasta) else "abiertos")
        rid = self._restaurante(restaurante)["restaurante_id"] if restaurante else None
        com = _norm(self._lugar(comunidad, "comunidad")) if comunidad else None
        pro = _norm(self._lugar(provincia, "provincia")) if provincia else None
        out = []
        for x in self._cambios:
            if ((tipo and x["tipo_alerta"] != tipo) or (sentido and x["direccion"] != sentido)
                    or (estado == "abiertos" and x["estado"] != "abierta") or (estado == "cerrados" and x["estado"] == "abierta")
                    or (rid and x.get("restaurante_id") != rid) or (canal and x.get("canal") != canal)
                    or (com and _norm(x.get("comunidad") or "") != com) or (pro and _norm(x.get("provincia") or "") != pro)
                    or (a and x["fecha_fin"] < a) or x["fecha_inicio"] > b):
                continue
            out.append(x)
        # Lo que más pesa primero: abiertos, fuera de una zona y por euros
        out.sort(key=lambda x: (x["estado"] != "abierta", bool(x.get("en_zona")), -abs(x["impacto_eur"] or 0), x["fecha_inicio"]))
        campos = ("tipo_alerta", "ambito", "lugar", "restaurante_id", "canal", "direccion", "fecha_inicio", "fecha_fin", "dias",
                  "estado", "desviacion_pct", "impacto_eur", "locales", "en_zona")
        filas = [{k: x.get(k) for k in campos} for x in out[:limite]]
        uno = len(out) == 1
        que = ((TIPOS_CAMBIO if uno else PLURAL_CAMBIO)[tipo] if tipo
               else "cambio de nivel, de tendencia o de zona" if uno else "cambios de nivel, de tendencia o de zona")
        cuando = (f"entre el {dia_txt(a)} y el {dia_txt(b)}" if a else f"hasta el {dia_txt(b)}") if (desde or hasta) else f"a {dia_txt(self.dia)}"
        abiertos = {"abiertos": " abierto" if uno else " abiertos", "cerrados": " cerrado" if uno else " cerrados",
                    "todos": ""}[estado]
        d = {"estado": estado, "desde": a, "hasta": b, "total": len(out), "mostrados": len(filas),
             "abiertos": sum(x["estado"] == "abierta" for x in out), "cambios": filas}
        if not out:
            return {"datos": d, "texto": f"No hay {que}{abiertos} con esos filtros {cuando}.", "fuentes": [f"Cambios y zonas {cuando}"]}
        t = (f"Hay {len(out)} {que}{abiertos} {cuando}" + (f"; se muestran {len(filas)}" if len(out) > len(filas) else "") + ":\n"
             + "\n".join(f"- {self._linea_cambio(x)}" for x in out[:limite]))
        con_cifras = [x for x in out[:limite] if x["desviacion_pct"] is not None]
        g = self._barras("Diferencia con lo habitual", [(x["lugar"] if x["ambito"] != "local" else f"{x['restaurante_id']} {x['canal']}",
                                                          x["desviacion_pct"]) for x in con_cifras]) if con_cifras else None
        return {"datos": d, "texto": t, "fuentes": [f"Cambios y zonas {cuando}", *([ESCALA] if len(out) > 1 else [])], "grafico": g}

    @staticmethod
    def _nombre(valor: str | None, agrupar: str) -> str:
        if agrupar == "tipologia":
            return TIPOLOGIA.get(valor or "", "Sin clasificar")
        if agrupar in ("comunidad", "provincia"):
            from .reto_web import _nombre_prov                # «comunidad-valenciana» -> «Comunitat Valenciana»
            return _nombre_prov(valor) if valor else "Sin ubicación"
        return valor or "?"

    def _estado_red(self, agrupar: str = "red", semanas: int = 4, canal: str | None = None, orden: str = "peor",
                    limite: int = 10) -> dict:
        fin = date.fromisoformat(self.dia)
        ini = max(self.primera, (fin - timedelta(days=7 * semanas - 1)).isoformat())
        # semana k (0 = la más antigua) de los días comparables: real y habitual
        tot: dict[str, list] = defaultdict(lambda: [[0.0, 0.0] for _ in range(semanas)])
        locales: dict[str, set] = defaultdict(set)
        for (rid, c), ps in self._series.items():
            if canal and c != canal:
                continue
            r = self._rest.get(rid, {})
            g = "red" if agrupar == "red" else rid if agrupar == "restaurante" else r.get(agrupar)
            for p in ps:
                if p["fecha"] < ini or not p["evaluable"] or p["ventas"] is None or not p["ventas_esperadas"]:
                    continue
                k = semanas - 1 - (fin - date.fromisoformat(p["fecha"])).days // 7
                tot[g][k][0] += p["ventas"]
                tot[g][k][1] += p["ventas_esperadas"]
                locales[g].add(rid)
        filas = []
        for g, sem in tot.items():
            real, hab = sum(x[0] for x in sem), sum(x[1] for x in sem)
            if hab <= 0:
                continue
            filas.append({"grupo": self._nombre(g, agrupar) if agrupar != "red" else "Toda la red", "clave": g,
                          "locales": len(locales[g]), "desviacion_pct": round((real / hab - 1) * 100, 1),
                          "semanas": [round((x[0] / x[1] - 1) * 100, 1) if x[1] > 0 else None for x in sem]})
        if not filas:
            raise Aviso(f"No hay días comparables entre el {dia_txt(ini)} y el {dia_txt(self.dia)}.")
        filas.sort(key=lambda x: (x["desviacion_pct"] if orden == "peor" else -x["desviacion_pct"], x["grupo"]))
        total, filas = len(filas), filas[:limite]
        periodo = f"últimas {semanas} semanas hasta el {dia_txt(self.dia)}" if semanas > 1 else f"última semana hasta el {dia_txt(self.dia)}"
        donde = f" en {CANAL_TXT[canal]}" if canal else ""
        if agrupar == "red":
            x = filas[0]
            t = (f"Toda la red{donde}, {periodo}: {pct(x['desviacion_pct'])} frente a lo habitual ({_n(x['locales'], 'local', 'locales')}). "
                 "Semana a semana, de la más antigua a la última: " + "; ".join(pct(v) for v in x["semanas"] if v is not None) + ".")
            g = self._barras("Semana a semana frente a lo habitual",
                             [(f"Semana {i + 1}", v) for i, v in enumerate(x["semanas"]) if v is not None])
        else:
            t = (f"Por {AGRUPAR_RED[agrupar]}{donde}, {periodo}, de {'peor' if orden == 'peor' else 'mejor'} a "
                 f"{'mejor' if orden == 'peor' else 'peor'} frente a lo habitual"
                 + (f" (se muestran {len(filas)} de {total})" if total > len(filas) else "") + ": "
                 + "; ".join(f"{x['grupo']} {pct(x['desviacion_pct'])} ({_n(x['locales'], 'local', 'locales')})" for x in filas) + ".")
            g = self._barras("Diferencia con lo habitual", [(x["grupo"], x["desviacion_pct"]) for x in filas])
        return {"datos": {"agrupar": agrupar, "canal": canal, "desde": ini, "hasta": self.dia, "semanas": semanas,
                          "total_grupos": total, "filas": filas},
                "texto": t, "fuentes": [f"Series del {dia_txt(ini)} al {dia_txt(self.dia)}", ESCALA], "grafico": g}

    def _patrones_dia(self, fecha: str | None = None) -> dict:
        f = self._fecha(fecha)
        if f not in self._grupos:
            hay = ", ".join(dia_txt(x) for x in sorted(self._grupos))
            raise Aviso(f"No tengo los patrones del {dia_txt(f)}" + (f": solo los del {hay}." if hay else "."))
        gs = self._grupos[f]
        al = self._filtrar(f, f)
        en = {i for g in gs for i in g["alertas"]}
        rank = sorted([{"que": "patrón", "nombre": f"{CANAL_TXT[g['canal']]} {g['ambito_texto']}", "locales": g["locales"],
                        "eur": round(g["eur_conjunto"], 2)} for g in gs]
                      + [{"que": "alerta", "nombre": f"{a['restaurante_id']}, {CANAL_TXT[a['canal']]}", "locales": 1,
                          "eur": round(a["impacto_eur"], 2), "alerta_id": a["alerta_id"]} for a in al if a["alerta_id"] not in en],
                      key=lambda x: -abs(x["eur"]))[:5]
        patrones = [{k: g[k] for k in ("canal", "tipo", "ambito_texto", "locales", "comparables", "parte_pct", "eur_conjunto",
                                       "pct_medio", "dias", "crece", "texto", "recomendacion")} for g in gs]
        if gs:
            t = (f"El {dia_txt(f)} hay {_n(len(gs), 'patrón', 'patrones')} en varios locales: "
                 + " ".join(f"{g['texto']} En conjunto, {eur(g['eur_conjunto'])}." for g in gs))
        else:
            t = f"El {dia_txt(f)} no hay patrones en varios locales: las alertas son de locales sueltos."
        if rank:
            t += " Lo que más dinero mueve ese día: " + "; ".join(
                f"{i}. {x['nombre']} ({x['que']}{', ' + _n(x['locales'], 'local', 'locales') if x['que'] == 'patrón' else ''}), {eur(x['eur'])}"
                for i, x in enumerate(rank, 1)) + "."
        return {"datos": {"fecha": f, "patrones": patrones, "mas_dinero": rank}, "texto": t,
                "fuentes": [f"Patrones y alertas del {dia_txt(f)}", ESCALA],
                "tarjetas": [a for a in al if a["alerta_id"] in {x.get("alerta_id") for x in rank}][:5],
                "grafico": self._barras("Lo que más dinero mueve", [(x["nombre"], x["eur"]) for x in rank], "€") if rank else None}

    def _dias_compartidos(self, desde: str | None = None, hasta: str | None = None) -> dict:
        b = self._fecha(hasta)
        a = max(self.primera, desde or (date.fromisoformat(b) - timedelta(days=27)).isoformat())
        if a > b:
            raise Aviso("La fecha de inicio es posterior a la de fin.")
        av = sorted((x for x in self._avisos if a <= x["fecha"] <= b), key=lambda x: (x["fecha"], x["ambito"]), reverse=True)
        filas = [{k: x.get(k) for k in ("fecha", "ambito", "canal", "tipo", "restaurantes", "texto")} for x in av[:MAX_FILAS]]
        periodo = f"del {dia_txt(a)} al {dia_txt(b)}"
        if not av:
            t = f"No hay días compartidos {periodo}: ningún día se desvió a la vez una parte grande de la red."
        else:
            t = (f"{_n(len(av), 'aviso', 'avisos')} de red {periodo}:\n" + "\n".join(
                f"- {dia_txt(x['fecha'])}, {x['ambito']}: {x['texto']}" for x in av[:MAX_FILAS]))
        return {"datos": {"desde": a, "hasta": b, "total": len(av), "avisos": filas}, "texto": t,
                "fuentes": [f"Avisos de red {periodo}"]}

    def _mis_tareas(self, estado: str | None = None) -> dict:
        ts = [t for t in self._tareas if not estado or t["estado"] == estado]
        cuenta = {e: sum(t["estado"] == e for t in self._tareas) for e in ESTADOS_TAREA}
        filas = [{"texto": str(t.get("texto", ""))[:200], "estado": ESTADOS_TAREA[t["estado"]], "alerta_id": t.get("alerta_id")}
                 for t in ts[:MAX_FILAS]]
        if not self._tareas:
            t = "Aún no hay tareas: aparecen al aceptar el plan de una alerta, en el briefing o en el detalle."
        else:
            t = (f"Hay {_n(len(self._tareas), 'tarea', 'tareas')}: {_n(cuenta['pend'], 'pendiente', 'pendientes')}, "
                 f"{cuenta['curso']} en curso y {_n(cuenta['hecho'], 'hecha', 'hechas')}." + ("\n" + "\n".join(f"- {x['texto']} ({x['estado']}"
                                                         + (f", {x['alerta_id']}" if x["alerta_id"] else "") + ")" for x in filas)
                                                 if filas else f" Ninguna {ESTADOS_TAREA[estado]}." if estado else ""))
        return {"datos": {"total": len(self._tareas), "por_estado": cuenta, "tareas": filas}, "texto": t,
                "fuentes": ["Tareas de la app"]}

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
