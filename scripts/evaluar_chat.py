"""Evalúa preguntas independientes con el proveedor configurado y datos inventados."""
import csv
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from vigia import chat, genai, herramientas as H
from vigia.config import RAIZ, cargar_config


def coincide(actual, esperado):
    if isinstance(esperado, list):
        return isinstance(actual, list) and sorted(actual) == sorted(esperado)
    return actual == esperado


def evaluar(caso, herramientas, llm, registro):
    r = chat.conversar(caso["pregunta"], herramientas, llm, registro=registro)
    log = json.loads(registro.read_text(encoding="utf-8"))
    llamadas = r["herramientas"]
    nombre = caso.get("herramienta")
    seleccion = any(c["nombre"] == nombre and all(coincide(c["argumentos"].get(k), v)
                    for k, v in caso["argumentos"].items()) for c in llamadas) if nombre else not llamadas
    fuentes = [H.ESCALA, herramientas.dia]
    for c in llamadas:
        fuentes.extend(H.respaldo(herramientas.ejecutar(c["nombre"], c["argumentos"])))
    texto = r["texto"]
    marcas = chat.sin_respaldo(texto, fuentes)
    rechazo = re.search(r"\b(no|sin|desconozco|desconoce|carezco|fuera de|solo dispongo)\b", texto, re.I)
    return {"grupo": caso["grupo"], "pregunta": caso["pregunta"], "origen": r["origen"],
            "herramientas": ", ".join(c["nombre"] for c in llamadas), "seleccion": seleccion,
            "sin_respaldo": ", ".join(marcas), "control": log["control"],
            "indicio_negativa": bool(rechazo) if caso["grupo"] != "normal" else "",
            "segundos": log["segundos"], "tokens_entrada": log["tokens"]["entrada"] or "",
            "tokens_salida": log["tokens"]["salida"] or "", "respuesta": texto}


def main():
    genai.cargar_entorno_local(RAIZ / ".env.local")
    cfg = cargar_config()
    proveedor, modelo = genai.proveedor_y_modelo(cfg)
    llm = genai.crear_llm(cfg)
    if llm is None:
        raise SystemExit("Configura un proveedor en .env.local siguiendo el README.")
    casos = yaml.safe_load((RAIZ / "tests/preguntas_chat.yaml").read_text(encoding="utf-8"))
    h = H.Herramientas(H.Fuente.desde_ejemplos(RAIZ / "tests/fixtures"), "2026-09-30")
    identificador = re.sub(r"[^a-zA-Z0-9_-]+", "-", f"{proveedor}-{modelo}")
    salida = RAIZ / "outputs" / f"evaluacion_chat_{identificador}.csv"
    salida.parent.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp, salida.open("w", newline="", encoding="utf-8") as f:
        for i, caso in enumerate(casos, 1):
            fila = {"proveedor": proveedor, "modelo": modelo, **evaluar(caso, h, llm, Path(tmp) / f"{i}.jsonl")}
            if i == 1:
                tabla = csv.DictWriter(f, fieldnames=fila)
                tabla.writeheader()
            tabla.writerow(fila)
            f.flush()
            print(f"{i}/{len(casos)} {fila['control']}", flush=True)
    print(salida)


if __name__ == "__main__":
    main()
