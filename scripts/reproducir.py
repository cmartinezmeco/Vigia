"""El flujo de `make todo` sin make (Windows): comprueba los datos, detecta, valida la entrega, prepara la web y pasa
las pruebas. La instalación va aparte (ver el README):

    python -m pip install -r requirements.txt
    python -m pip install -e . --no-deps
    python scripts/reproducir.py                 # todo
    python scripts/reproducir.py --sin-test      # sin las pruebas
    python scripts/reproducir.py --solo-comprobar

Para en el primer paso que falle y dice cuánto ha tardado cada uno.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FICHEROS = ("ventas_diarias.csv", "restaurantes.csv", "calendario.csv")


def comprobar(datos: Path) -> bool:
    faltan = [f for f in FICHEROS if not (datos / f).is_file()]
    validador = datos / "validar_entrega.py"
    if faltan:
        print(f"Faltan en {datos}: {', '.join(faltan)}.")
        print("Copia ahí los CSV del reto (carpeta de datos del zip de estudiantes). No se suben al repositorio.")
        return False
    print(f"Datos del reto en {datos}: {', '.join(FICHEROS)}"
          + ("" if validador.is_file() else ". Falta validar_entrega.py: la entrega no se podrá validar."))
    return True


def paso(nombre: str, orden: list[str]) -> bool:
    print(f"\n== {nombre}: {' '.join(orden)}", flush=True)
    ini = time.time()
    r = subprocess.run(orden, cwd=RAIZ, env={**os.environ, "PYTHONUTF8": "1"})
    print(f"== {nombre}: {'bien' if r.returncode == 0 else 'FALLO'} en {time.time() - ini:.0f} s", flush=True)
    return r.returncode == 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--datos", default="data/rbe")
    p.add_argument("--solo-comprobar", action="store_true")
    p.add_argument("--sin-test", action="store_true")
    a = p.parse_args()
    datos = (RAIZ / a.datos) if not Path(a.datos).is_absolute() else Path(a.datos)
    if not comprobar(datos):
        return 1
    if a.solo_comprobar:
        return 0
    vigia = [sys.executable, "-m", "vigia.cli"]
    pasos = [("Detección", [*vigia, "detectar", "--datos", a.datos]),
             ("Validación", [sys.executable, str(datos / "validar_entrega.py"), "outputs/anomalias.csv"]),
             ("Histórico para la web", [*vigia, "hoy"])]
    if not a.sin_test:
        pasos.append(("Pruebas", [sys.executable, "-m", "pytest", "-q"]))
    for nombre, orden in pasos:
        if not paso(nombre, orden):
            return 1
    print("\nListo: outputs/anomalias.csv validado y outputs/vigia_app.html para abrir. Para la web con IA: vigia servir")
    return 0


if __name__ == "__main__":
    sys.exit(main())
