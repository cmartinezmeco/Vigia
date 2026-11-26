"""Capa de IA generativa con controles: redacta y responde, pero no calcula ni decide.

Diseño (lo que el reto llama "explicación generada con controles"):
  1. Los números los calcula el pipeline. El modelo solo recibe FICHAS de hechos (JSON) ya verificados.
  2. Instrucciones cerradas: no inventar cifras ni causas; las causas son hipótesis a revisar.
  3. Validación posterior: toda cifra del texto generado debe existir en las fichas. Si no, se descarta
     la respuesta y se devuelve la versión determinista (plantillas de explain.py).
  4. Sin clave o sin red, todo funciona igual en modo plantilla: la IA es una mejora, no una dependencia.

Proveedor configurable (genai.proveedor o VIGIA_LLM_PROVIDER): none | claude-indesia | anthropic | openai | azure.
  - claude-indesia: ANTHROPIC_ENDPOINT, AZURE_OPENAI_API_KEY y VIGIA_LLM_MODEL.
  - anthropic: ANTHROPIC_API_KEY y VIGIA_LLM_MODEL.
  - openai:    OPENAI_API_KEY, VIGIA_LLM_MODEL y, opcionalmente, OPENAI_BASE_URL (servidores compatibles).
  - azure:     Azure OpenAI de la plataforma de IndesIA. AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY y
               AZURE_OPENAI_DEPLOYMENT (nombre del despliegue; también vale VIGIA_LLM_MODEL).
               Versión de la API: AZURE_OPENAI_API_VERSION o genai.azure_api_version.
Las claves solo se leen de variables de entorno: nunca se escriben en el código ni en la configuración.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from http.client import HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit
from typing import Callable

import pandas as pd

from . import explain
from .config import Cfg

SISTEMA = """Eres el copiloto de Vigía, una herramienta de Restaurant Brands Europe que avisa de anomalías y cambios de tendencia en ventas de restaurantes. Hablas con equipos de Operaciones y BI, no con técnicos.

Reglas que no puedes romper:
1. Usa únicamente los hechos de las FICHAS que recibes. No añadas cifras, fechas, restaurantes ni comparaciones que no estén ahí.
2. No afirmes causas. Lo que explica una alerta no se conoce: propón qué revisar, como hipótesis.
3. Lenguaje de negocio, en español, frases cortas. Prohibido: z-score, CUSUM, outlier, baseline, residuo, desviación típica, modelo. Di "lo habitual", "nivel anterior", "restaurantes comparables".
4. Si la pregunta no se puede responder con las fichas, dilo y sugiere qué filtro usar.
5. Copia las cifras tal cual aparecen (mismo redondeo). No hagas cálculos nuevos.
6. Sé breve: máximo 120 palabras salvo que te pidan detalle. Escribe en texto plano, con párrafos cortos.
Si enumeras puntos, escribe cada uno en su propia línea. Termina siempre la última frase."""

IDIOMA_NOMBRE = {"es": "español", "pt": "portugués de Portugal", "it": "italiano", "en": "inglés"}
REVISAR = {"es": "Qué revisar", "pt": "O que rever", "it": "Cosa controllare", "en": "What to check"}


def sistema(idioma: str = "es") -> str:
    """Las mismas reglas, pidiendo la respuesta en el idioma de la interfaz."""
    if idioma not in IDIOMA_NOMBRE or idioma == "es":
        return SISTEMA
    return SISTEMA.replace("en español", f"en {IDIOMA_NOMBRE[idioma]}") + (
        f"\n7. Responde siempre en {IDIOMA_NOMBRE[idioma]}, aunque las fichas estén en español; "
        "traduce también los nombres de canal y los tipos de alerta, pero no los nombres de restaurante.")


def _campo(r: dict, campo: str, idioma: str) -> str:
    return str(r.get(f"{campo}_{idioma}") or r.get(campo, "")) if idioma != "es" else str(r.get(campo, ""))


LLM = Callable[[str, str], str]   # (sistema, usuario) -> texto


def cargar_entorno_local(ruta: Path) -> None:
    """Configuración opcional del copiloto. El entorno del proceso tiene prioridad."""
    if ruta.is_file():
        campos = {"VIGIA_LLM_PROVIDER", "VIGIA_LLM_MODEL", "ANTHROPIC_ENDPOINT", "AZURE_OPENAI_API_KEY",
                  "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION"}
        for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
            nombre, sep, valor = linea.partition("=")
            if sep and nombre.strip() in campos:
                os.environ.setdefault(nombre.strip(), valor.strip().strip("\"'"))


def _post_azure(url, ruta: str, cuerpo: dict, cabeceras: dict) -> dict:
    conexion = HTTPSConnection(url.hostname, timeout=30)
    try:
        conexion.request("POST", ruta, json.dumps(cuerpo), {"Content-Type": "application/json", **cabeceras})
        respuesta = conexion.getresponse()
        if respuesta.status != 200:
            raise RuntimeError(f"Azure HTTP {respuesta.status}")
        return json.load(respuesta)
    finally:
        conexion.close()


def _sin_razonamiento(modelo: str, cfg: Cfg) -> dict:
    """Los Claude 5.5 razonan por defecto y, con un tope corto, gastan todo en pensar y no escriben nada. El copiloto
    redacta sobre fichas ya calculadas, así que se apaga donde se puede: Sonnet 5.5 con «between_tools» (no admite
    «disabled»), Haiku con «disabled». Opus 5.5 no se puede apagar: se baja el esfuerzo."""
    if modelo.startswith("claude-sonnet-5-5"):
        return {"thinking": {"type": "between_tools"}}
    if modelo.startswith("claude-haiku"):
        return {"thinking": {"type": "disabled"}}
    return {"output_config": {"effort": str(cfg.genai.get("esfuerzo", "low"))}}


def _claude_indesia(modelo: str, cfg: Cfg) -> LLM | None:
    url = urlsplit(os.environ.get("ANTHROPIC_ENDPOINT", "").strip())
    clave = os.environ.get("AZURE_OPENAI_API_KEY", "").strip()
    if (not clave or not modelo or url.scheme != "https" or not url.hostname
            or not url.hostname.endswith((".services.ai.azure.com", ".cognitiveservices.azure.com"))
            or url.path != "/anthropic/v1/messages"):
        return None

    def llamar(sistema: str, usuario: str) -> str:
        cuerpo = {"model": modelo, "max_tokens": int(cfg.genai.get("max_tokens", 4000)), "system": sistema,
                  "messages": [{"role": "user", "content": usuario}], **_sin_razonamiento(modelo, cfg)}
        mensaje = _post_azure(url, url.path, cuerpo, {"anthropic-version": "2023-06-01", "x-api-key": clave})
        llamar.uso = mensaje.get("usage") or {}             # tokens de entrada y salida, para el registro del chat
        if mensaje.get("stop_reason") in ("max_tokens", "refusal"):
            raise ValueError(f"Respuesta incompleta de Claude ({mensaje.get('stop_reason')})")
        return "".join(b["text"] for b in mensaje["content"] if b["type"] == "text")
    return llamar


def proveedor_y_modelo(cfg: Cfg) -> tuple[str, str]:
    """Proveedor de IA activo y modelo (en Azure, el nombre del despliegue)."""
    proveedor = (os.environ.get("VIGIA_LLM_PROVIDER") or cfg.genai.proveedor or "none").lower()
    modelo = os.environ.get("VIGIA_LLM_MODEL") or cfg.genai.modelo or ""
    if proveedor == "azure":
        modelo = os.environ.get("AZURE_OPENAI_DEPLOYMENT") or modelo
    return proveedor, modelo


def _chat_openai(cliente, modelo: str, temperatura: float) -> LLM:
    """Llamada de chat para OpenAI y Azure OpenAI.

    Los modelos de razonamiento (serie o y gpt-5) no admiten temperature ni max_tokens; si el servicio los
    rechaza, se repite la llamada con max_completion_tokens y sin temperatura.
    """
    estado = {"moderno": False}

    def llamar(sistema: str, usuario: str) -> str:
        mensajes = [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]
        if not estado["moderno"]:
            try:
                r = cliente.chat.completions.create(model=modelo, temperature=temperatura, max_tokens=700,
                                                    messages=mensajes)
                return r.choices[0].message.content or ""
            except Exception as e:                           # noqa: BLE001
                texto = str(e)
                if "max_tokens" not in texto and "temperature" not in texto:
                    raise
                estado["moderno"] = True
        r = cliente.chat.completions.create(model=modelo, max_completion_tokens=2000, messages=mensajes)
        return r.choices[0].message.content or ""
    return llamar


def crear_llm(cfg: Cfg) -> LLM | None:
    """Devuelve una función (sistema, usuario) -> texto, o None si no hay proveedor configurado."""
    proveedor, modelo = proveedor_y_modelo(cfg)
    temperatura = float(cfg.genai.temperatura)
    if proveedor == "none":
        return None
    if proveedor == "claude-indesia":
        return _claude_indesia(modelo, cfg)
    if proveedor == "azure":
        endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "").strip()
        clave = os.environ.get("AZURE_OPENAI_API_KEY", "").strip()
        version = (os.environ.get("AZURE_OPENAI_API_VERSION") or cfg.genai.get("azure_api_version")
                   or "2024-10-21")
        faltan = [n for n, v in (("AZURE_OPENAI_ENDPOINT", endpoint), ("AZURE_OPENAI_API_KEY", clave),
                                 ("AZURE_OPENAI_DEPLOYMENT", modelo)) if not v]
        if faltan:
            print(f"[vigia] Azure OpenAI sin configurar (faltan {', '.join(faltan)}): se usan las plantillas.",
                  file=sys.stderr)
            return None
        url = urlsplit(endpoint)
        if url.path.rstrip("/") == "/openai/responses":
            if url.scheme != "https" or not (url.hostname or "").endswith(
                    (".cognitiveservices.azure.com", ".openai.azure.com", ".services.ai.azure.com")):
                return None
            ruta = url.path + "?" + (url.query or f"api-version={version}")

            def responder_azure(sistema: str, usuario: str) -> str:
                mensaje = _post_azure(url, ruta, {"model": modelo, "instructions": sistema, "input": usuario,
                                                  "store": False}, {"api-key": clave})
                responder_azure.uso = mensaje.get("usage") or {}
                if mensaje.get("status") != "completed":
                    raise ValueError("Respuesta incompleta de Azure OpenAI")
                return "".join(b["text"] for item in mensaje["output"] if item["type"] == "message"
                               for b in item["content"] if b["type"] == "output_text")
            return responder_azure
        from openai import AzureOpenAI
        cliente = AzureOpenAI(azure_endpoint=endpoint, api_key=clave, api_version=version)
        return _chat_openai(cliente, modelo, temperatura)
    if not modelo:
        return None
    if proveedor == "anthropic":
        import anthropic
        cliente = anthropic.Anthropic()                      # usa ANTHROPIC_API_KEY

        def llamar(sistema: str, usuario: str) -> str:
            r = cliente.messages.create(model=modelo, max_tokens=700, temperature=temperatura, system=sistema,
                                        messages=[{"role": "user", "content": usuario}])
            return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        return llamar
    if proveedor == "openai":
        from openai import OpenAI
        cliente = OpenAI()                                   # usa OPENAI_API_KEY y, si existe, OPENAI_BASE_URL
        return _chat_openai(cliente, modelo, temperatura)
    raise ValueError(f"Proveedor de IA no soportado: {proveedor}")


# ---------------------------------------------------------------- control de cifras
_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _canon(tok: str) -> str | None:
    """Forma canónica de una cifra escrita en español: sin separador de miles, punto decimal, sin ceros finales."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", tok):              # 31.865 -> miles
        tok = tok.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", tok):        # 1.234,5
        tok = tok.replace(".", "").replace(",", ".")
    else:
        tok = tok.replace(",", ".")
    try:
        v = float(tok)
    except ValueError:
        return None
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v - round(v)) > 1e-9 else f"{round(v):d}"


def _cifras(texto: str) -> set[str]:
    """Cifras de una fuente: valor exacto y también redondeado a entero (se permite redondear, no inventar)."""
    out = set()
    for tok in _NUM.findall(texto):
        c = _canon(tok)
        if c is not None:
            out |= {c, f"{round(float(c)):d}"}
    return out


def cifras_no_respaldadas(texto: str, fuentes: list[str]) -> set[str]:
    """Cifras del texto generado que no aparecen en ninguna fuente (fichas + textos deterministas)."""
    permitidas: set[str] = {str(i) for i in range(0, 11)} | {"100", "12", "28"}
    for f in fuentes:
        permitidas |= _cifras(f)
    propias = {_canon(tok) for tok in _NUM.findall(texto)} - {None}
    return {c for c in propias if c not in permitidas}


def _fuentes(regs: list[dict]) -> list[str]:
    out = []
    for r in regs:
        out.append(json.dumps(explain.ficha(r), ensure_ascii=False))
        out.extend(str(r.get(c, "")) for c in ["titulo", "explicacion", "recomendacion"] + explain.CAMPOS_IDIOMA)
    return out


# ---------------------------------------------------------------- redacción de una alerta
def _texto_para_interfaz(texto: str) -> str:
    texto = re.sub(r"\*\*(.+?)\*\*", r"\1", texto.strip())
    return re.sub(r"(?m)^[ \t]*[-*] +", "• ", texto)


def redactar_alerta(alerta: dict, llm: LLM | None, idioma: str = "es") -> dict:
    """Explicación de una alerta. Con IA si está disponible y pasa el control; si no, plantilla."""
    idioma = idioma if idioma in IDIOMA_NOMBRE else "es"
    base = {"texto": f"{_campo(alerta, 'explicacion', idioma)}\n\n{REVISAR[idioma]}: {_campo(alerta, 'recomendacion', idioma)}",
            "origen": "plantilla"}
    if llm is None:
        return base
    usuario = ("Redacta en 3-4 frases la explicación de esta alerta para un responsable de zona y termina con "
               f"'{REVISAR[idioma]}:' y una o dos acciones.\n\nFICHA:\n" + json.dumps(explain.ficha(alerta), ensure_ascii=False, indent=1)
               + "\n\nTEXTO BASE (puedes reformularlo, no ampliarlo):\n" + base["texto"])
    try:
        texto = _texto_para_interfaz(llm(sistema(idioma), usuario))
    except Exception as e:  # red, cuota, clave...
        return {**base, "aviso": f"IA no disponible ({type(e).__name__}); se muestra la explicación estándar."}
    malas = cifras_no_respaldadas(texto, _fuentes([alerta]))
    if malas or not texto:
        return {**base, "aviso": f"La respuesta de la IA incluía cifras no verificadas ({', '.join(sorted(malas))}); se descarta."}
    return {"texto": texto, "origen": "ia"}


# ---------------------------------------------------------------- preguntas sobre la tabla de alertas
def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()


def seleccionar(pregunta: str, alertas: pd.DataFrame, n: int = 12) -> pd.DataFrame:
    """Recupera las alertas relevantes para una pregunta (filtros por lo que se menciona + prioridad)."""
    q = _norm(pregunta)
    al = alertas[alertas.agrupada_en == ""] if "agrupada_en" in alertas else alertas
    m = re.search(r"\ba\d{5}\b", q)
    if m:
        return alertas[alertas.alerta_id.str.lower() == m.group(0)]
    filtros = 0
    for col in ("restaurante", "restaurante_id", "provincia", "marca", "zona"):
        vals = [v for v in al[col].dropna().unique() if len(str(v)) >= 3 and _norm(v) in q]
        if vals:
            al, filtros = al[al[col].isin(vals)], filtros + 1
    if "burger" in q or re.search(r"\bbk\b", q):
        al = al[al.marca == "Burger King"]
    canales = [c for c in al.canal.unique() if _norm(c) in q and c != "Todos los canales"]
    if canales:
        al = al[al.canal.isin(canales)]
    for pais, claves in {"ES": ["espana"], "PT": ["portugal"], "IT": ["italia"]}.items():
        if any(k in q for k in claves):
            al = al[al.pais == pais]
    if any(k in q for k in ("abiert", "ahora", "activa", "sigue", "en curso")):
        al = al[al.estado == "abierta"] if (al.estado == "abierta").any() else al
    if any(k in q for k in ("caida", "caen", "cae ", "baja", "pierd", "peor")):
        al = al[al.direccion == "caída"]
    elif any(k in q for k in ("subida", "suben", "sube ", "crec", "mejor")):
        al = al[al.direccion == "subida"]
    if "tendencia" in q or "gradual" in q:
        al = al[al.tipo_alerta == "cambio_tendencia"]
    elif "nivel" in q or "sostenid" in q:
        al = al[al.tipo_alerta.isin(["cambio_nivel", "cambio_tendencia"])]
    elif "mercado" in q or "general" in q:
        al = al[al.tipo_alerta == "mercado"]
    elif "puntual" in q or "dia atipico" in q:
        al = al[al.tipo_alerta == "puntual"]
    # Periodo: el que se pida; si no se pide ninguno, lo reciente (90 días) cuando haya algo, y si no todo el histórico
    hasta = alertas.fecha_fin.max()
    m = re.search(r"ultim[oa]s? (\d+) dias", q)
    dias = int(m.group(1)) if m else 14 if "semana" in q else 30 if any(k in q for k in ("reciente", "primero", "hoy")) else None
    if any(k in q for k in ("historico", "todo el periodo", "siempre")):
        dias = 0
    if dias is None:
        dias = 90 if (al.fecha_fin >= hasta - pd.Timedelta(days=90)).any() else 0
    if dias:
        al = al[al.fecha_fin >= hasta - pd.Timedelta(days=dias)]
    out = al.sort_values("score", ascending=False).head(n)
    out.attrs["dias"] = dias
    return out


def _respuesta_plantilla(sel: pd.DataFrame) -> str:
    if sel.empty:
        return "No hay alertas que encajen con esa pregunta. Prueba a nombrar un restaurante, un canal, un país o un tipo de alerta."
    dias = sel.attrs.get("dias")
    donde = f"En los últimos {dias} días" if dias else "En todo el periodo cargado"
    if len(sel) == 1:
        r = sel.iloc[0]
        return f"{r.alerta_id}, prioridad {r.prioridad.lower()}. {r.explicacion}\n\nQué revisar: {r.recomendacion}"
    lin = [f"{donde} hay {len(sel)} alertas que encajan; juntas suman {explain.eur(sel.impacto_eur.sum())} frente a lo habitual.", ""]
    for i, r in enumerate(sel.head(5).itertuples(), 1):
        lin.append(f"{i}. {r.alerta_id} (prioridad {r.prioridad.lower()}). {r.titulo}: {explain.eur(r.impacto_eur)}")
    if len(sel) > 5:
        lin.append(f"Hay {len(sel) - 5} más en la lista de alertas.")
    lin += ["", f"Por dónde empezar ({sel.iloc[0].alerta_id}): {sel.iloc[0].recomendacion}"]
    return "\n".join(lin)


def responder(pregunta: str, alertas: pd.DataFrame, llm: LLM | None, n: int = 12, idioma: str = "es") -> dict:
    """Responde una pregunta de negocio usando solo la tabla de alertas."""
    sel = seleccionar(pregunta, alertas, n)
    base = {"texto": _respuesta_plantilla(sel), "origen": "plantilla", "alertas": sel.alerta_id.tolist()}
    if llm is None or sel.empty:
        return base
    regs = sel.to_dict("records")
    idioma = idioma if idioma in IDIOMA_NOMBRE else "es"
    fichas = [explain.ficha(r) | {"titulo": _campo(r, "titulo", idioma), "que_revisar": _campo(r, "recomendacion", idioma)} for r in regs]
    usuario = (f"PREGUNTA: {pregunta}\n\nFICHAS ({len(fichas)} alertas, ordenadas por prioridad):\n"
               + json.dumps(fichas, ensure_ascii=False, indent=1)
               + "\n\nResponde a la pregunta citando el identificador de cada alerta que menciones.")
    try:
        texto = _texto_para_interfaz(llm(sistema(idioma), usuario))
    except Exception as e:
        return {**base, "aviso": f"IA no disponible ({type(e).__name__}); respuesta estándar."}
    malas = cifras_no_respaldadas(texto, _fuentes(regs) + [pregunta, base["texto"]])
    if malas or not texto:
        return {**base, "aviso": f"La respuesta de la IA incluía cifras no verificadas ({', '.join(sorted(malas))}); se descarta."}
    return {"texto": texto, "origen": "ia", "alertas": sel.alerta_id.tolist()}
