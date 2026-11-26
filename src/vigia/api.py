"""Consultas del contrato sobre lo que deja `vigia detectar` en outputs/rbe (salida_app.py) o sobre los ejemplos del
repositorio."""

from __future__ import annotations

import json
import math
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs

from . import contrato, herramientas
from .config import RAIZ, cargar_config
from .simulacion import FICHEROS, MANIFIESTO

HISTORICO_PAGINA = 50
CHAT_DIAS = 90            # días de series que puede consultar el chat
SERIE_DIAS = 28
RED_DIAS = 90
RED_LOCAL_DIAS = 7
COLUMNAS_RED = ["fecha", "restaurante_id", "ventas", "ventas_esperadas", "evaluable"]


def resumen_red(series, alertas, ini: str, fin: str) -> dict:
    """Evolución diaria de toda la red entre `ini` y `fin` y cómo va cada restaurante en los 7 días hasta `fin`.

    `series` son puntos (fecha, restaurante_id, ventas, ventas_esperadas, evaluable) que cubren desde 6 días antes
    de `fin` si hace falta; `alertas`, las alertas del rango. Las ventas y lo habitual se suman solo en los días que
    se pueden comparar (evaluables, con ventas y con referencia), para que la desviación no mezcle cosas distintas.
    """
    import pandas as pd

    s = pd.DataFrame(series, columns=COLUMNAS_RED) if not isinstance(series, pd.DataFrame) else series[COLUMNAS_RED]
    s = s[s.fecha <= fin]
    con_ventas = s[s.ventas.notna()]
    comp = con_ventas[con_ventas.ventas_esperadas.notna() & con_ventas.evaluable.fillna(False).astype(bool)]
    al = pd.DataFrame(alertas, columns=["fecha", "restaurante_id", "tipo"]) if not isinstance(alertas, pd.DataFrame)         else alertas[["fecha", "restaurante_id", "tipo"]]
    por_dia = comp.groupby("fecha")[["ventas", "ventas_esperadas"]].sum()
    activos = con_ventas.groupby("fecha").restaurante_id.nunique()
    cuenta = al.groupby(["fecha", "tipo"]).size().unstack(fill_value=0)
    puntos = []
    d, final = date.fromisoformat(ini), date.fromisoformat(fin)
    while d <= final:
        f = d.isoformat()
        v, e = (float(por_dia.at[f, "ventas"]), float(por_dia.at[f, "ventas_esperadas"])) if f in por_dia.index else (0.0, 0.0)
        caidas = int(cuenta.at[f, "caida"]) if f in cuenta.index and "caida" in cuenta else 0
        subidas = int(cuenta.at[f, "subida"]) if f in cuenta.index and "subida" in cuenta else 0
        puntos.append({"fecha": f, "ventas": round(v, 2), "ventas_esperadas": round(e, 2),
                       "desviacion_pct": round((v / e - 1) * 100, 2) if e > 0 else None,
                       "restaurantes": int(activos.get(f, 0)), "alertas": caidas + subidas,
                       "caidas": caidas, "subidas": subidas})
        d += timedelta(days=1)
    desde7 = (final - timedelta(days=RED_LOCAL_DIAS - 1)).isoformat()
    ult = comp[comp.fecha >= desde7].groupby("restaurante_id")[["ventas", "ventas_esperadas"]].sum()
    hoy = al[al.fecha == fin].groupby("restaurante_id").size()
    locales = []
    for rid in sorted(con_ventas[con_ventas.fecha >= desde7].restaurante_id.unique()):
        v, e = (float(ult.at[rid, "ventas"]), float(ult.at[rid, "ventas_esperadas"])) if rid in ult.index else (0.0, 0.0)
        locales.append({"restaurante_id": rid, "desviacion_pct": round((v / e - 1) * 100, 2) if e > 0 else None,
                        "alertas": int(hoy.get(rid, 0))})
    return {"puntos": puntos, "locales": locales}


class ErrorAPI(ValueError):
    def __init__(self, mensaje: str, estado: int = 400, que_hacer: str | None = None):
        super().__init__(mensaje)
        self.estado = estado
        self.que_hacer = que_hacer


def _normal(texto: str | None) -> str:
    normal = "".join(c for c in unicodedata.normalize("NFKD", texto or "").casefold()
                     if not unicodedata.combining(c))
    return " ".join(normal.replace("-", " ").split())


def parametros(nombre: str, consulta: str | dict) -> dict:
    """Convierte los números de la URL y aplica las reglas del contrato."""
    if isinstance(consulta, str):
        campos = parse_qs(consulta, keep_blank_values=True, max_num_fields=20, strict_parsing=True)
        if any(len(v) != 1 for v in campos.values()):
            raise ErrorAPI("Cada parámetro debe aparecer una sola vez.")
        datos = {k: v[0] for k, v in campos.items()}
        for k in ("pagina", "por_pagina"):
            if k in datos:
                try:
                    datos[k] = int(datos[k])
                except ValueError:
                    raise ErrorAPI(f"«{k}» debe ser un número entero.") from None
    else:
        datos = consulta
    errores = contrato.validar_peticion(nombre, datos)
    if errores:
        raise ErrorAPI("; ".join(errores))
    return datos


class DatosAPI:
    def __init__(self, salida: Path, ejemplos: Path | None = RAIZ / "tests" / "fixtures", cfg=None):
        self.salida = salida
        ficheros = [salida / MANIFIESTO, *(salida / f"{tabla}.parquet" for tabla in FICHEROS)]
        presentes = [f.is_file() for f in ficheros]
        self.sinteticos = not any(presentes)
        if not self.sinteticos and not all(presentes):
            raise ErrorAPI("Las salidas de la detección para la app están incompletas.", 503,
                           "Ejecuta vigia detectar y reinicia vigia servir.")
        self.ejemplos = {}
        if self.sinteticos:
            if ejemplos is None or not ejemplos.is_dir():
                raise ErrorAPI("No hay resultados de la detección.", 503, "Ejecuta vigia detectar y reinicia vigia servir.")
            fuente = herramientas.Fuente.desde_ejemplos(ejemplos)
            series = [{**p, "restaurante_id": rid, "canal": canal}
                      for (rid, canal), ps in fuente.series.items() for p in ps]
            activos = {}
            filas = {}
            for p in series:
                f = p["fecha"]
                activos.setdefault(f, set())
                filas.setdefault(f, 0)
                if p["ventas"] is not None:
                    activos[f].add(p["restaurante_id"])
                    filas[f] += 1
            dias = [{"fecha": f, "filas": filas[f], "restaurantes_revisados": len(rs)} for f, rs in activos.items()]
            dia = json.loads((ejemplos / "dia.json").read_text(encoding="utf-8"))
            avisos = [{**a, "fecha": dia["dia_simulado"]} for a in dia["avisos_red"]]
            self.ejemplos = dict(alertas=fuente.alertas, restaurantes=fuente.restaurantes,
                                 series=series, dias=dias, avisos_red=avisos)
            self.cambios = fuente.cambios
        else:
            # Cambios de nivel, de tendencia y zonas (salida_app.cambios): opcionales, para el asistente
            ruta = salida / "cambios.parquet"
            if ruta.is_file():
                from pyarrow import parquet

                self.cambios = parquet.read_table(ruta).to_pylist()
            else:
                self.cambios = []
        self.dias = {r["fecha"]: r for r in self.leer("dias")}
        self.primera, self.ultima = min(self.dias), max(self.dias)
        self.restaurantes = {r["restaurante_id"]: r for r in self.leer("restaurantes")}
        self.cfg = cfg if cfg is not None else cargar_config()
        self._grupos: dict[str, list[dict]] = {}
        self._fuentes_chat: dict[str, herramientas.Fuente] = {}
        self.llm = None                 # el servidor pone aquí el modelo si hay IA configurada
        self.registro_chat: Path | None = None

    def leer(self, tabla: str, **filtros) -> list[dict]:
        """Pasa los filtros al lector Parquet para cargar solo filas de interés."""
        condiciones = [(c.split("__")[0], op, v) for c, (op, v) in filtros.items()]
        if self.sinteticos:
            import operator

            ops = {"=": operator.eq, "<=": operator.le, ">=": operator.ge}
            return [r for r in self.ejemplos[tabla]
                    if all(ops[op](r[c], v) for c, op, v in condiciones)]
        from pyarrow import parquet

        # Los dos extremos de fecha se representan con claves distintas hasta montar los predicados.
        return parquet.read_table(self.salida / f"{tabla}.parquet", filters=condiciones or None).to_pylist()

    def tabla(self, tabla: str, columnas: list[str] | None = None, **filtros):
        """Como `leer`, pero en un DataFrame y solo con las columnas pedidas (para sumar muchas filas)."""
        import pandas as pd

        if self.sinteticos:
            filas = pd.DataFrame(self.leer(tabla, **filtros))
            return filas[columnas] if columnas and not filas.empty else filas
        from pyarrow import parquet

        condiciones = [(c.split("__")[0], op, v) for c, (op, v) in filtros.items()]
        return parquet.read_table(self.salida / f"{tabla}.parquet", columns=columnas,
                                  filters=condiciones or None).to_pandas()

    def _dia(self, fecha: str | None) -> str:
        dia = fecha or self.ultima
        if dia not in self.dias:
            raise ErrorAPI(f"La fecha simulada debe estar entre {self.primera} y {self.ultima}.")
        return dia

    def _rango(self, dia: str, desde: str | None, hasta: str | None, dias: int | None = None) -> tuple[str, str]:
        fin = hasta or dia
        if not self.primera <= fin <= dia:
            raise ErrorAPI(f"La fecha final debe estar entre {self.primera} y el día simulado {dia}.")
        defecto = (date.fromisoformat(fin) - timedelta(days=dias - 1)).isoformat() if dias else self.primera
        ini = desde or max(self.primera, defecto)
        if ini > fin or ini < self.primera:
            raise ErrorAPI(f"El rango debe empezar a partir del {self.primera} y terminar como máximo el {dia}.")
        return ini, fin

    def _avisos(self, dia: str) -> list[dict]:
        return [{k: v for k, v in a.items() if k != "fecha"}
                for a in self.leer("avisos_red", fecha=("=", dia))]

    def estado(self) -> dict:
        return {"servidor": True, "ia": False, "proveedor": None, "modelo": None,
                "dia_simulado": self.ultima, "primera_fecha": self.primera,
                "ultima_fecha": self.ultima, "sinteticos": self.sinteticos}

    def dia(self, fecha: str | None = None) -> dict:
        dia = self._dia(fecha)
        alertas = sorted(self.leer("alertas", fecha=("=", dia)),
                         key=lambda a: (-a["prioridad_puntos"], a["alerta_id"]))
        return {"dia_simulado": dia, "alertas": alertas, "avisos_red": self._avisos(dia), "grupos": self.grupos(dia),
                "resumen": {"alertas": len(alertas), "alertas_altas": sum(a["prioridad"] == "alta" for a in alertas),
                            "eur_por_debajo": round(sum(min(0, a["impacto_eur"]) for a in alertas), 2),
                            "eur_por_encima": round(sum(max(0, a["impacto_eur"]) for a in alertas), 2),
                            "restaurantes_revisados": self.dias[dia]["restaurantes_revisados"],
                            "restaurantes_con_alerta": len({a["restaurante_id"] for a in alertas})}}

    def grupos(self, dia: str) -> list[dict]:
        """Patrones en varios locales del día: alertas parecidas en varios locales (grupos.py), solo hasta ese día."""
        import pandas as pd

        from . import grupos

        if dia not in self._grupos:
            desde = (date.fromisoformat(dia) - timedelta(days=int(self.cfg.get("grupos", {}).get("ventana_dias", 2)))).isoformat()
            alertas = self.tabla("alertas", ["restaurante_id", "canal", "fecha", "tipo", "metrica", "impacto_eur",
                                             "desviacion_pct", "alerta_id"], fecha=(">=", desde), fecha__fin=("<=", dia))
            activos = self.tabla("series", ["restaurante_id", "canal", "ventas"], fecha=("=", dia))
            activos = activos[activos.ventas.notna()] if not activos.empty else activos
            self._grupos[dia] = grupos.agrupar(alertas, pd.DataFrame(list(self.restaurantes.values())), activos, dia, self.cfg)
        return self._grupos[dia]

    def historico(self, fecha=None, desde=None, hasta=None, comunidad=None, provincia=None, canal=None,
                   tipo=None, prioridad=None, buscar=None, orden="prioridad",
                   pagina=1, por_pagina=HISTORICO_PAGINA) -> dict:
        dia = self._dia(fecha)
        ini, fin = self._rango(dia, desde, hasta)
        filtros = {k: ("=", v) for k, v in (("canal", canal), ("tipo", tipo), ("prioridad", prioridad)) if v}
        filas = self.leer("alertas", fecha=(">=", ini), fecha__fin=("<=", fin), **filtros)
        if comunidad or provincia or buscar:
            def coincide(a):
                rid = a["restaurante_id"]
                r = self.restaurantes.get(rid, {})
                return ((not comunidad or _normal(comunidad) == _normal(r.get("comunidad")))
                        and (not provincia or _normal(provincia) == _normal(r.get("provincia")))
                        and (not buscar or _normal(buscar) in _normal(rid)))

            filas = [a for a in filas if coincide(a)]
        campo = {"prioridad": "prioridad_puntos", "impacto": "impacto_eur", "score": "score", "fecha": "fecha"}[orden]
        filas.sort(key=lambda a: a["alerta_id"])
        filas.sort(key=lambda a: a[campo], reverse=True)
        inicio = (pagina - 1) * por_pagina
        return {"dia_simulado": dia, "total": len(filas), "pagina": pagina, "por_pagina": por_pagina,
                "alertas": filas[inicio:inicio + por_pagina]}

    def red(self, fecha=None, desde=None, hasta=None) -> dict:
        """Toda la red día a día hasta el día simulado (por defecto, los últimos 90) y cada local en su última semana."""
        dia = self._dia(fecha)
        ini, fin = self._rango(dia, desde, hasta, RED_DIAS)
        lectura = min(ini, (date.fromisoformat(fin) - timedelta(days=RED_LOCAL_DIAS - 1)).isoformat())
        series = self.tabla("series", COLUMNAS_RED, fecha=(">=", lectura), fecha__fin=("<=", fin))
        alertas = self.tabla("alertas", ["fecha", "restaurante_id", "tipo"], fecha=(">=", ini), fecha__fin=("<=", fin))
        if series.empty:
            series = series.reindex(columns=COLUMNAS_RED)
        if alertas.empty:
            alertas = alertas.reindex(columns=["fecha", "restaurante_id", "tipo"])
        return {"dia_simulado": dia, **resumen_red(series, alertas, ini, fin)}

    def restaurante(self, id: str, fecha=None) -> dict:
        dia = self._dia(fecha)
        r = self.restaurantes.get(id)
        if r is None:
            raise ErrorAPI("Restaurante desconocido.", 404)
        puntos = self.leer("series", restaurante_id=("=", id), fecha=("<=", dia))
        canales = sorted({p["canal"] for p in puntos if p["ventas"] is not None})
        if not canales:
            raise ErrorAPI("Este restaurante aún no tiene datos en el día simulado.", 404)
        ultimas = self.leer("alertas", restaurante_id=("=", id), fecha=("<=", dia))
        ultimas.sort(key=lambda a: (a["fecha"], a["prioridad_puntos"], a["alerta_id"]), reverse=True)
        return {"dia_simulado": dia, "restaurante": {**r, "canales": canales}, "ultimas_alertas": ultimas[:10]}

    def serie(self, restaurante: str, canal: str, fecha=None, desde=None, hasta=None) -> dict:
        dia = self._dia(fecha)
        ini, fin = self._rango(dia, desde, hasta, SERIE_DIAS)
        filtros = {"restaurante_id": ("=", restaurante), "canal": ("=", canal)}
        filas = self.leer("series", fecha=(">=", ini), fecha__fin=("<=", fin), **filtros)
        if not filas and not self.leer("series", fecha=("<=", dia), **filtros):
            raise ErrorAPI("No hay datos para ese restaurante y canal hasta el día simulado.", 404)
        alertas = self.leer("alertas", fecha=(">=", ini), fecha__fin=("<=", fin), **filtros)
        ids = {a["fecha"]: a["alerta_id"] for a in alertas}
        por_fecha = {p["fecha"]: p for p in filas}

        def banda(p, campo, esp):
            if f"{campo}_banda" in p:
                return p[f"{campo}_banda"]
            escala = p.get(f"{campo}_escala")
            return [esp * math.exp(x * escala) for x in (-2.5, 2.5)] if esp is not None and escala is not None else None

        puntos = []
        inicio, final = date.fromisoformat(ini), date.fromisoformat(fin)
        for i in range((final - inicio).days + 1):
            f = (inicio + timedelta(days=i)).isoformat()
            p = por_fecha.get(f, {})
            ev, ek = p.get("ventas_esperadas"), p.get("tickets_esperados")
            puntos.append({"fecha": f, "ventas": p.get("ventas"), "ventas_esperadas": ev, "ventas_banda": banda(p, "ventas", ev),
                           "tickets": p.get("tickets"), "tickets_esperados": ek, "tickets_banda": banda(p, "tickets", ek),
                           "evaluable": p.get("evaluable", False), "motivo_exclusion": p.get("motivo_exclusion", "Sin ventas ese día"),
                           "alerta_id": ids.get(f)})
        return {"dia_simulado": dia, "restaurante_id": restaurante, "canal": canal, "puntos": puntos}

    def _fuente_chat(self, dia: str) -> herramientas.Fuente:
        """Lo que pueden consultar las herramientas del chat: las alertas hasta el día simulado y las series de los
        últimos CHAT_DIAS días. Se guarda por día: la siguiente pregunta del mismo día no vuelve a leer nada."""
        if dia not in self._fuentes_chat:
            desde = max(self.primera, (date.fromisoformat(dia) - timedelta(days=CHAT_DIAS - 1)).isoformat())
            series: dict[tuple[str, str], list[dict]] = {}
            for p in self.leer("series", fecha=(">=", desde), fecha__fin=("<=", dia)):
                series.setdefault((p["restaurante_id"], p["canal"]), []).append(p)
            for ps in series.values():
                ps.sort(key=lambda p: p["fecha"])
            self._fuentes_chat = {dia: herramientas.Fuente(self.leer("alertas", fecha=("<=", dia)),
                                                           list(self.restaurantes.values()), series,
                                                           cambios=self.cambios, grupos={dia: self.grupos(dia)},
                                                           avisos=self.leer("avisos_red", fecha=("<=", dia)))}
        return self._fuentes_chat[dia]

    def copilot(self, pregunta: str, fecha=None, alerta_id=None, idioma=None, historial=None, tareas=None) -> dict:
        """Con modelo (self.llm), el chat con herramientas y memoria de chat.py; sin modelo, la plantilla.
        `tareas` son las de la app (viven en el navegador): llegan con la pregunta para que se pueda preguntar por ellas."""
        from . import chat

        if not pregunta.strip():
            raise ErrorAPI("Falta la pregunta.")
        dia = self._dia(fecha)
        if alerta_id and not self.leer("alertas", alerta_id=("=", alerta_id), fecha=("<=", dia)):
            raise ErrorAPI("Alerta desconocida para el día simulado.", 404)
        h = herramientas.Herramientas(self._fuente_chat(dia), dia, tareas)
        r = chat.conversar(pregunta, h, self.llm, historial, idioma or "es", alerta_id, self.registro_chat)
        return {"dia_simulado": dia, **r}

    def alerta(self, alerta_id: str, fecha: str | None = None) -> dict:
        dia = self._dia(fecha)
        filas = self.leer("alertas", alerta_id=("=", alerta_id), fecha=("<=", dia))
        if not filas:
            raise ErrorAPI("Alerta desconocida para el día simulado.", 404)
        return filas[0]
