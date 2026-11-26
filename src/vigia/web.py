"""Aplicación web de Vigía: un único HTML (datos + interfaz) y un servidor mínimo para el copilot con IA.

Dos formas de uso, misma interfaz:
  · `vigia ejecutar`  -> outputs/vigia_app.html, autocontenido. Se abre con doble clic o se comparte como fichero.
                         El copilot responde con el motor determinista (sin IA).
  · `vigia servir`    -> http://localhost:8000. La misma página, y además el copilot usa IA generativa
                         con control de cifras, y las valoraciones de las alertas se guardan en outputs/feedback.csv.

Sin dependencias extra: el servidor es `http.server` de la librería estándar.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from . import api, contrato, explain, genai, geo
from .config import RAIZ, Cfg, cargar_config
from .io import FLAGS, TOTAL
from .montaje import RECURSOS, WEB, construir_html, estilos, html_servidor, logica
from .pipeline import Resultado, serie_alerta

CAMBIOS = ("cambio_nivel", "cambio_tendencia", "recuperacion")
CAMPOS = ["alerta_id", "prioridad", "score", "restaurante_id", "restaurante", "marca", "pais", "provincia", "zona",
          "canal", "tipo_alerta", "tipo_negocio", "direccion", "fecha_inicio", "fecha_fin", "fecha_deteccion", "dias",
          "estado", "real_eur", "esperado_eur", "desviacion_pct", "impacto_eur", "desviacion_actual_pct",
          "impacto_proyectado_4s_eur", "palanca", "tickets_pct", "ticket_medio_pct", "comparables_pct", "calendario",
          "calendario_cerca", "confianza", "confianza_motivo", "severidad", "persistencia", "comp_impacto",
          "alertas_previas_12m", "canales_afectados", "agrupada_en", "n_restaurantes", "titulo", "explicacion",
          "recomendacion", *explain.CAMPOS_IDIOMA]
PUNTOS_MAX = 480_000          # tope de valores de serie embebidos (real + habitual)


def _limpio(v):
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 3)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def _ints(x) -> list:
    return [None if not np.isfinite(v) else int(round(float(v))) for v in np.asarray(x, dtype=float)]


def _rangos(flag: np.ndarray) -> list[list[int]]:
    idx = np.where(flag > 0)[0]
    if len(idx) == 0:
        return []
    cortes = np.where(np.diff(idx) > 1)[0]
    ini = np.r_[idx[0], idx[cortes + 1]]
    fin = np.r_[idx[cortes], idx[-1]]
    return [[int(a), int(b)] for a, b in zip(ini, fin)]


def datos_app(res: Resultado) -> dict:
    """Todo lo que necesita la interfaz, en un diccionario serializable."""
    panel, v = res.panel, res.aj_v
    T, S = panel.T, panel.S
    n_dias = int(min(T, max(120, PUNTOS_MAX // (2 * S))))
    i0 = T - n_dias                                   # primer día embebido (índice global)
    fechas = panel.fechas

    series = {}
    for j, s in enumerate(panel.series.itertuples(index=False)):
        esc = v.s_rapido[i0:, j][::7]
        series[f"{s.restaurante_id}|{s.canal}"] = {
            "r": _ints(v.y[i0:, j]), "e": _ints(v.esp_rapido[i0:, j]),
            "s": [None if not np.isfinite(x) else round(float(x), 3) for x in esc]}

    # Alertas (principales y agrupadas) con lo necesario para pintarlas
    alertas = []
    al = res.alertas[res.alertas.t_fin >= i0].sort_values("score", ascending=False)
    serie_id = panel.series.restaurante_id + "|" + panel.series.canal
    for a in al.to_dict("records"):
        item = {c: _limpio(a.get(c)) for c in CAMPOS}
        item["t0"], item["t1"] = int(a["t_ini"]) - i0, int(a["t_fin"]) - i0
        item["td"] = int((pd.Timestamp(a["fecha_deteccion"]) - fechas[0]).days) - i0
        if a["tipo_alerta"] == "mercado":
            s = serie_alerta(res, a, margen=63)
            item["serie"] = {"i0": int((s.fecha.iloc[0] - fechas[0]).days) - i0, "r": _ints(s.real), "e": _ints(s.esperado)}
        else:
            item["k"] = serie_id.iloc[int(a["j"])]
            if a["tipo_alerta"] in CAMBIOS:
                # Dentro del episodio, lo habitual es "cómo estaba antes del cambio"
                s = serie_alerta(res, a, margen=0)
                item["eo"] = _ints(s.esperado.values[: int(a["t_fin"]) - int(a["t_ini"]) + 1])
        alertas.append(item)

    # Pulso de la red: desviación propia semanal de cada restaurante frente a su nivel anterior
    n_sem = int(min(52, n_dias // 7))
    tot = panel.series[panel.series.canal == TOTAL]
    matriz = {}
    for j, s in zip(tot.index, tot.itertuples(index=False)):
        e = v.e_lento[T - 7 * n_sem:, j].reshape(n_sem, 7)
        ok = np.isfinite(e).sum(1) >= 4
        with np.errstate(all="ignore"):
            m = np.where(ok, np.expm1(np.nanmean(np.where(np.isfinite(e), e, np.nan), axis=1)) * 100, np.nan)
        matriz[s.restaurante_id] = [None if not np.isfinite(x) else round(float(x), 1) for x in m]

    restaurantes, por_provincia = [], {}
    tiene_coord = {"lat", "lon"} <= set(panel.series.columns)
    for rid, g in panel.series.groupby("restaurante_id", sort=True):
        s = g.iloc[0]
        if tiene_coord and pd.notna(s.lat) and pd.notna(s.lon):
            coord = (round(float(s.lat), 3), round(float(s.lon), 3))
        else:
            n = por_provincia.get((s.pais, s.provincia), 0)
            por_provincia[(s.pais, s.provincia)] = n + 1
            coord = geo.situar(s.provincia, s.pais, n)
        jt = g.index[g.canal == TOTAL]
        vol = float(np.nanmedian(v.y[-90:, jt[0]])) if len(jt) and np.isfinite(v.y[-90:, jt[0]]).any() else 0.0
        restaurantes.append({"id": rid, "nombre": s.nombre, "marca": s.marca, "pais": s.pais, "provincia": s.provincia,
                             "zona": s.zona, "tipologia": s.tipologia, "tamano": s.get("tamano"), "ubicacion": s.get("ubicacion"), "lat": coord[0] if coord else None,
                             "lon": coord[1] if coord else None, "vol": round(vol),
                             "canales": [c for c in g.canal if c != TOTAL],
                             "apertura": _limpio(s.fecha_apertura) if pd.notna(s.fecha_apertura) else None,
                             "cierre": _limpio(s.fecha_cierre) if pd.notna(s.fecha_cierre) else None})

    # Calendario por país·marca (para anotar los gráficos)
    calendario = {}
    for (pais, marca), g in tot.groupby(["pais", "marca"]):
        j = g.index[0]
        fest = []
        for t in np.where(panel.flags["festivo"][i0:, j] > 0)[0]:
            nombre = ""
            for clave in ((fechas[i0 + t], pais, marca), (fechas[i0 + t], pais, None)):
                nombre = nombre or panel.nombres.get(clave, {}).get("nombre_festivo", "")
            fest.append([int(t), nombre])
        camp = []
        for a, b in _rangos(panel.flags["campania"][i0:, j]):
            nombre = ""
            for clave in ((fechas[i0 + a], pais, marca), (fechas[i0 + a], pais, None)):
                nombre = nombre or panel.nombres.get(clave, {}).get("nombre_campania", "")
            camp.append([a, b, nombre])
        calendario[f"{pais}|{marca}"] = {"festivos": fest, "campanias": camp,
                                         "eventos": [int(t) for t in np.where(panel.flags["evento"][i0:, j] > 0)[0]]}

    metricas = {k: val for k, val in res.metricas.items() if not k.startswith("_")} if res.metricas else None
    efectos = {c: {f: round(float(np.expm1(b[f])) * 100, 1) for f in FLAGS} for c, b in v.betas.items()}
    d, p = res.cfg.deteccion, res.cfg.priorizacion
    return {
        "generado": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "f0": fechas[i0].strftime("%Y-%m-%d"), "hasta": fechas[-1].strftime("%Y-%m-%d"),
        "desde": fechas[0].strftime("%Y-%m-%d"), "n_dias": n_dias, "n_sem": n_sem,
        "sinteticos": "sintetico" in str(res.cfg.datos.dir).lower(),
        "restaurantes": restaurantes, "series": series, "alertas": alertas, "matriz": matriz,
        "calendario": calendario, "metricas": metricas, "efectos": efectos,
        "mapa": json.loads((WEB / "mapa.json").read_text(encoding="utf-8")),
        "umbrales": {"z_puntual": float(d.z_puntual), "desviacion_min_pct": float(d.desviacion_min_pct) * 100,
                     "cambio_min_pct": float(d.cambio_min_pct) * 100, "cambio_min_lento_pct": float(d.cambio_min_lento_pct) * 100,
                     "persistencia_min_dias": int(d.persistencia_min_dias), "max_dias_cambio": int(d.max_dias_cambio),
                     "impacto_ref_eur": float(p.impacto_ref_eur), "peso_impacto": float(p.peso_impacto),
                     "peso_severidad": float(p.peso_severidad), "peso_persistencia": float(p.peso_persistencia),
                     "umbral_alta": float(p.umbral_alta), "umbral_media": float(p.umbral_media)},
    }


# ------------------------------------------------------------------ datos del front (vista compacta de datos_app)
MARCA_CORTA = {"Burger King": "BK", "Popeyes": "PLK", "Tim Hortons": "TH"}
PROPIOS = ("ES", "PT", "IT")


def _desv_std(xs: list) -> float:
    xs = [x for x in xs if x is not None]
    if len(xs) < 6:
        return 0.0
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def _texto(v) -> str | None:
    """Texto de un código del maestro; None si no hay dato (NaN, vacío, guion o N/D)."""
    return None if v is None or (isinstance(v, float) and math.isnan(v)) or str(v).strip() in ("", "-", "N/D") else str(v)


def datos_front(res: Resultado, n_top: int = 40, dias: int = 182) -> dict:
    """Lo que pinta la interfaz: alertas prioritarias con su ventana de serie, red semanal, mapa y matriz.

    Se deriva de datos_app() para que haya una sola fuente de verdad. Índices de día: 0 = D['f0'], hoy = n_dias-1.
    """
    D = datos_app(res)
    N = D["n_dias"]; HOY = N - 1; L = min(dias, N); I0 = HOY - L + 1; n_sem = max(4, min(26, N // 7))
    M = D["mapa"]

    def P(lat, lon):
        return ((lon - M["lon0"]) * M["c"] * M["k"], (M["lat1"] - lat) * M["k"])

    x0, y0 = P(47.3, -10.2); x1, y1 = P(35.6, 19.2)          # España, Portugal e Italia con margen
    vb = [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]

    principales = [a for a in D["alertas"] if not a.get("agrupada_en")]
    principales.sort(key=lambda a: (a["estado"] != "abierta", -(a["score"] or 0)))
    con_serie = [a for a in principales if a.get("k") in D["series"]]
    top = con_serie[:n_top]

    # Ventana de serie de cada alerta prioritaria: 75 días antes, el episodio y lo que venga después
    win = {}
    for a in top:
        S = D["series"][a["k"]]
        i0 = max(0, a["t0"] - 75); i1 = min(HOY, max(a["t1"] + 35, a["t0"] + 120))
        r, e = S["r"][i0:i1 + 1], S["e"][i0:i1 + 1]
        pre = [r[i] - e[i] for i in range(min(75, len(r))) if r[i] is not None and e[i] is not None]
        win[a["alerta_id"]] = {"i0": i0, "r": r, "e": e, "sd": round(_desv_std(pre))}

    abiertas_por_rest: dict[str, int] = {}
    for a in top:
        if a["estado"] == "abierta":
            abiertas_por_rest[a["restaurante_id"]] = abiertas_por_rest.get(a["restaurante_id"], 0) + 1

    def media4(v):
        xs = [x for x in (v or [])[-4:] if x is not None]
        return round(sum(xs) / len(xs), 1) if xs else None

    rest, mat = [], []
    for r in D["restaurantes"]:
        lat, lon = r["lat"], r["lon"]
        # sin coordenadas no se inventa una posición: el local sale en la tabla y en las alertas, no en el mapa
        x, y = P(lat, lon) if lat is not None and lon is not None else (None, None)
        m4 = media4(D["matriz"].get(r["id"]))
        item = {"id": r["id"], "n": r["nombre"], "m": MARCA_CORTA.get(r["marca"], r["marca"]), "pais": r["pais"],
                "prov": _texto(r["provincia"]), "zona": _texto(r["zona"]), "tip": _texto(r["tipologia"]),
                "tam": _texto(r["tamano"]), "ubi": _texto(r["ubicacion"]),
                "x": None if x is None else round((x - vb[0]) / vb[2] * 100, 2),
                "y": None if y is None else round((y - vb[1]) / vb[3] * 100, 2), "vol": r["vol"], "m4": m4, "ab": abiertas_por_rest.get(r["id"], 0)}
        rest.append(item)
        v = D["matriz"].get(r["id"])
        if v:
            mat.append({"id": r["id"], "n": item["n"], "m": item["m"], "pais": r["pais"], "v": v[-n_sem:], "m4": m4, "ab": item["ab"]})

    # Red semana a semana: ventas de todos los totales frente a lo habitual
    claves = [f"{r['id']}|{TOTAL}" for r in D["restaurantes"] if f"{r['id']}|{TOTAL}" in D["series"]]
    sem, sem_a, sem_r = [], [], []
    for w in range(n_sem - 1, -1, -1):
        b = HOY - 7 * w; a0 = b - 6; real = esp = 0.0
        for k in claves:
            S = D["series"][k]
            for i in range(max(0, a0), b + 1):
                if S["r"][i] is not None and S["e"][i] is not None:
                    real += S["r"][i]; esp += S["e"][i]
        sem.append(round((real / esp - 1) * 100, 2) if esp else 0.0); sem_a.append(a0); sem_r.append(round(real))

    todas = [[a["alerta_id"], a["restaurante_id"], a["t0"], a["t1"], a["td"], round(a["score"] or 0), (a["prioridad"] or "B")[0],
              1 if a["direccion"] == "subida" else -1, round(a["impacto_eur"] or 0), a["tipo_alerta"], a["canal"]] for a in principales]

    # Calendario para anotar los gráficos: el del país y marca con más alertas prioritarias
    cuenta: dict[str, int] = {}
    for a in top:
        cuenta[f"{a['pais']}|{a['marca']}"] = cuenta.get(f"{a['pais']}|{a['marca']}", 0) + 1
    cal = D["calendario"].get(max(cuenta, key=cuenta.get) if cuenta else "", {}) or next(iter(D["calendario"].values()), {})
    fest = [[i - I0, n] for i, n in cal.get("festivos", []) if i >= I0]
    camp = [[a - I0, b - I0, n] for a, b, n in cal.get("campanias", []) if b >= I0]

    g = (D["metricas"] or {}).get("global") or {}
    return {"hoy": HOY, "i0": I0, "L": L, "f0": D["f0"], "hasta": D["hasta"], "generado": D["generado"],
            "sinteticos": D["sinteticos"], "rest": rest,
            "mapa": {"vb": vb, "propios": " ".join(p["d"] for p in M["paises"] if p["iso"] in PROPIOS),
                     "otros": " ".join(p["d"] for p in M["paises"] if p["iso"] not in PROPIOS)},
            "top": top, "series": {}, "mat": mat, "sem": sem, "semA": sem_a, "semR": sem_r, "todas": todas,
            "fest": fest, "camp": camp, "win": win,
            "met": {"f1": g.get("f1"), "p": g.get("precision"), "r": g.get("recall")}}


def generar_app(res: Resultado, ruta: str | Path | None = None) -> Path:
    ruta = Path(ruta or Path(res.cfg.salida.dir) / "vigia_app.html")
    ruta = ruta if ruta.is_absolute() else RAIZ / ruta
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(construir_html(res.front if hasattr(res, "front") else datos_front(res)), encoding="utf-8")
    return ruta


# ------------------------------------------------------------------ servidor
def _acepta_gzip(encabezado: str) -> bool:
    for codificacion in encabezado.lower().split(","):
        nombre, _, parametros = codificacion.strip().partition(";")
        if nombre == "gzip":
            calidad = next((p.strip()[2:] for p in parametros.split(";") if p.strip().startswith("q=")), "1")
            try:
                return float(calidad) > 0
            except ValueError:
                return False
    return False


def crear_servidor(res: Resultado | None, puerto: int = 8000, host: str = "127.0.0.1", *,
                   directorio_api: Path = RAIZ / "outputs" / "rbe", cfg: Cfg | None = None) -> ThreadingHTTPServer:
    if host != "127.0.0.1":
        raise ValueError("Vigía solo escucha en 127.0.0.1.")
    cfg = res.cfg if res is not None else cfg or cargar_config()
    alertas_interfaz = res.alertas if res is not None else pd.DataFrame(columns=["alerta_id"])
    html = html_servidor().encode("utf-8")
    texto_json = "application/json; charset=utf-8"
    recursos = {"/assets/app.css": ("text/css; charset=utf-8", estilos(incrustar=False).encode("utf-8")),
                "/assets/app.js": ("text/javascript; charset=utf-8", logica().encode("utf-8"))}
    if res is not None:
        front = res.front if hasattr(res, "front") else datos_front(res)
        recursos["/api/interfaz"] = (texto_json, json.dumps(front, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    comprimidos = {ruta: gzip.compress(cuerpo, compresslevel=5) for ruta, (_, cuerpo) in recursos.items()}
    datos_api, fallo_api = None, None
    try:
        datos_api = api.DatosAPI(directorio_api, cfg=cfg)
    except api.ErrorAPI as exc:
        fallo_api = exc
    except (OSError, ImportError, ValueError):
        fallo_api = api.ErrorAPI("No se pudo leer el histórico precalculado.", 503,
                                "Instala las dependencias y ejecuta vigia detectar.")
    llm = genai.crear_llm(cfg)
    proveedor, modelo = genai.proveedor_y_modelo(cfg)
    salida = Path(cfg.salida.dir)
    salida = salida if salida.is_absolute() else RAIZ / salida
    if datos_api is not None:
        datos_api.llm = llm
        datos_api.registro_chat = salida / "chat_registro.jsonl"     # local: outputs/ no se sube
    cerrojo = threading.Lock()
    indice = alertas_interfaz.set_index("alerta_id", drop=False)

    class Manejador(BaseHTTPRequestHandler):
        def _enviar(self, cuerpo: bytes, tipo: str, codigo: int = 200, *,
                    gzip_bytes: bytes | None = None, cache: str = "no-store") -> None:
            admite_gzip = gzip_bytes is not None and _acepta_gzip(self.headers.get("Accept-Encoding", ""))
            if admite_gzip:
                cuerpo = gzip_bytes
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", cache)
            if gzip_bytes is not None:
                self.send_header("Vary", "Accept-Encoding")
            if admite_gzip:
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def _json(self, obj, codigo: int = 200) -> None:
            cuerpo = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
            self._enviar(cuerpo, texto_json, codigo)

        def _error(self, exc: api.ErrorAPI) -> None:
            self._json({"error": str(exc), "que_hacer": exc.que_hacer}, exc.estado)

        def _contrato(self, nombre: str, consulta: str | dict) -> None:
            try:
                if fallo_api:
                    raise fallo_api
                campos = api.parametros(nombre, consulta)
                if nombre == "feedback":
                    a = datos_api.alerta(campos["alerta_id"], campos.get("fecha"))
                    self._guardar(campos["alerta_id"], campos["valor"], a["tipo"], a["score"], "feedback-api.csv")
                    self._json({"guardado": True})
                else:
                    self._json(getattr(datos_api, nombre)(**campos))
            except api.ErrorAPI as exc:
                self._error(exc)
            except ValueError:
                self._error(api.ErrorAPI("Petición no válida."))
            except OSError:
                self._error(api.ErrorAPI("No se pudo acceder a las salidas locales.", 503,
                                         "Ejecuta vigia detectar y reinicia vigia servir."))

        def _guardar(self, aid, valor, tipo, score, fichero="feedback.csv") -> None:
            with cerrojo:
                salida.mkdir(parents=True, exist_ok=True)
                ruta = salida / fichero
                nuevo = not ruta.exists()
                with ruta.open("a", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    if nuevo:
                        w.writerow(["momento", "alerta_id", "valoracion", "tipo_alerta", "score"])
                    w.writerow([pd.Timestamp.now().isoformat(timespec="seconds"), aid, valor, tipo, score])

        def do_GET(self) -> None:  # noqa: N802
            url = urlsplit(self.path)
            ruta = url.path
            nombre = ruta.removeprefix("/api/")
            if ruta in ("/", "/index.html"):
                self._enviar(html, "text/html; charset=utf-8")
            elif ruta in recursos:
                tipo, cuerpo = recursos[ruta]
                self._enviar(cuerpo, tipo, gzip_bytes=comprimidos[ruta],
                             cache="no-cache" if ruta.startswith("/assets/") else "no-store")
            elif ruta == "/favicon.ico":
                # El icono lo pone logo.js al arrancar; el navegador lo pide antes: sin contenido, sin error en consola
                self.send_response(204)
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
            elif ruta == "/api/interfaz":
                self._error(api.ErrorAPI("Todavía no hay datos para la interfaz.", 503,
                                         "Ejecuta vigia detectar y reinicia vigia servir."))
            elif ruta.startswith("/assets/") and ruta.removeprefix("/assets/") in RECURSOS:
                fichero = ruta.removeprefix("/assets/")
                self._enviar((WEB / fichero).read_bytes(), RECURSOS[fichero], cache="public, max-age=3600")
            elif ruta == "/api/interfaz/estado":
                self._json({"servidor": True, "ia": llm is not None, "proveedor": proveedor if llm else None,
                            "modelo": modelo if llm else None})
            elif ruta.startswith("/api/") and contrato.METODOS.get(nombre) == "GET":
                self._contrato(nombre, url.query)
            else:
                self._error(api.ErrorAPI("Ruta no encontrada.", 404))

        def do_POST(self) -> None:  # noqa: N802
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 <= n <= 20_000:
                    raise ValueError
                datos = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(datos, dict):
                    raise ValueError
            except (ValueError, UnicodeError):
                return self._error(api.ErrorAPI("Petición no válida."))
            nombre = self.path.removeprefix("/api/")
            if self.path.startswith("/api/") and contrato.METODOS.get(nombre) == "POST":
                return self._contrato(nombre, datos)
            aid = str(datos.get("alerta_id") or "")
            idioma = str(datos.get("idioma") or "es")
            if self.path == "/api/interfaz/copilot":
                if res is None:
                    return self._error(api.ErrorAPI("Todavía no hay alertas para la interfaz.", 503, "Ejecuta vigia detectar."))
                pregunta = str(datos.get("pregunta") or "")[:600].strip()
                if not pregunta:
                    return self._json({"error": "falta la pregunta"}, 400)
                alertas = alertas_interfaz
                if aid in indice.index:                      # pregunta sobre una alerta concreta y sus canales
                    alertas = alertas_interfaz[(alertas_interfaz.alerta_id == aid) | (alertas_interfaz.agrupada_en == aid)]
                    pregunta = f"{pregunta} ({aid})" if aid.lower() not in pregunta.lower() else pregunta
                return self._json(genai.responder(pregunta, alertas, llm, int(cfg.genai.max_alertas_contexto), idioma))
            if self.path == "/api/explicar":
                if aid not in indice.index:
                    return self._json({"error": "alerta desconocida"}, 404)
                return self._json(genai.redactar_alerta(indice.loc[aid].to_dict(), llm, idioma))
            if self.path == "/api/interfaz/feedback":
                valor = str(datos.get("valor") or "")
                if aid not in indice.index or valor not in ("util", "ruido", "conocida", ""):
                    return self._json({"error": "valoración no válida"}, 400)
                a = indice.loc[aid]
                self._guardar(aid, valor, a.tipo_alerta, a.score)
                return self._json({"guardado": True})
            return self._error(api.ErrorAPI("Ruta no encontrada.", 404))

        def log_message(self, formato, *args) -> None:        # silencio: es una demo, no un servidor de producción
            pass

    return ThreadingHTTPServer((host, puerto), Manejador)


def servir(res: Resultado | None, puerto: int = 8000, host: str = "127.0.0.1", *, cfg: Cfg | None = None) -> None:
    cfg = res.cfg if res is not None else cfg or cargar_config()
    srv = crear_servidor(res, puerto, host, cfg=cfg)
    ia = genai.crear_llm(cfg) is not None
    print(f"Vigía en http://{host}:{puerto}  ·  copilot: {'IA generativa con control de cifras' if ia else 'respuestas estándar (IA no configurada)'}")
    print("Ctrl+C para parar.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
