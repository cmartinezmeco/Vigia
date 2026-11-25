"""Comprueba los archivos preparados para commit en el índice de Git."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath

LIMITE_BYTES = 5_000_000
RECURSOS_VISUALES = {".gif", ".jpg", ".jpeg", ".png", ".svg", ".webp", ".woff2"}
CARPETAS_VISUALES = ("docs/media/", "src/vigia/web/")
RESTAURANTE = re.compile(r"R\d{3}", re.IGNORECASE)
FECHA = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}[^,;\t|]*)?|\d{1,2}/\d{1,2}/\d{4}")
IMPORTE = re.compile(r"[+-]?\d+(?:[.,]\d+)?(?:\s*€)?")
SEPARADOR = re.compile(r"[,;\t|]")
CLAVE = re.compile(
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|"
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b"
    r"""|\b(?:api[_-]?key|[A-Z0-9_]+_API_KEY|access[_-]?token|client[_-]?secret|password)"""
    r"""["']?\s*[:=]\s*["']?[A-Za-z0-9_+/.-]{16,}(?=["'\s,;\]]|$)""",
    re.IGNORECASE,
)


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE).stdout


def ruta_protegida(ruta: str) -> bool:
    ruta = ruta.casefold()
    nombre = PurePosixPath(ruta).name
    return (
        ruta.startswith(("data/rbe/", "outputs/rbe/"))
        or nombre in {".env", "anomalias.csv"}
        or nombre.startswith(".env.")
    )


def fila_rbe(texto: str) -> bool:
    for linea in texto.splitlines():
        if not RESTAURANTE.search(linea):
            continue
        campos = [campo.strip(' "\'') for campo in SEPARADOR.split(linea)]
        if (
            any(RESTAURANTE.fullmatch(campo) for campo in campos)
            and any(FECHA.fullmatch(campo) for campo in campos)
            and any(IMPORTE.fullmatch(campo) for campo in campos)
        ):
            return True
    return False


def motivo(ruta: str) -> str | None:
    if ruta_protegida(ruta):
        return "ruta reservada para datos, resultados reales o credenciales"
    indice = f":{ruta}"
    tamano = int(git("cat-file", "-s", indice))
    visual = ruta.startswith(CARPETAS_VISUALES) and PurePosixPath(ruta).suffix.lower() in RECURSOS_VISUALES
    if tamano > LIMITE_BYTES and not visual:
        return "supera los 5 MB"
    contenido = git("cat-file", "blob", indice)
    if contenido.startswith((b"\xff\xfe", b"\xfe\xff")):
        texto = contenido.decode("utf-16", errors="replace")
    elif b"\0" in contenido:
        return None
    else:
        texto = contenido.decode("utf-8-sig", errors="replace")
    if CLAVE.search(texto):
        return "posible clave o credencial"
    if fila_rbe(texto):
        return "fila con identificador de restaurante, fecha e importe"
    return None


def main() -> int:
    try:
        preparados = git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z", "--")
        rechazados = [
            (ruta, problema)
            for ruta in preparados.decode("utf-8", errors="surrogateescape").split("\0")
            if ruta and (problema := motivo(ruta))
        ]
    except (OSError, subprocess.CalledProcessError):
        print("No se pudo comprobar el índice de Git.", file=sys.stderr)
        return 1
    for ruta, problema in rechazados:
        print(f"{ruta}: {problema}", file=sys.stderr)
    if rechazados:
        print("Revisa los archivos preparados antes de hacer el commit.", file=sys.stderr)
        return 1
    print("Archivos preparados comprobados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
