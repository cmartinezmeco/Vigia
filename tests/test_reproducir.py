import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "reproducir.py"
CSV = ("ventas_diarias.csv", "restaurantes.csv", "calendario.csv")


@pytest.mark.parametrize("opciones", [[], ["--solo-comprobar"]])
def test_falta_el_validador(opciones, tmp_path):
    for nombre in CSV:
        (tmp_path / nombre).touch()

    resultado = subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPT), "--datos", str(tmp_path), *opciones],
        capture_output=True, text=True, encoding="utf-8",
    )

    assert resultado.returncode == 1
    assert "validar_entrega.py" in resultado.stdout
    assert "== Detección" not in resultado.stdout


def test_comprobacion_enumera_todos_los_ausentes(tmp_path):
    ficheros = (*CSV, "validar_entrega.py")
    orden = [sys.executable, "-X", "utf8", str(SCRIPT), "--datos", str(tmp_path), "--solo-comprobar"]
    resultado = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8")
    assert resultado.returncode == 1
    assert all(nombre in resultado.stdout for nombre in ficheros)

    for nombre in ficheros:
        (tmp_path / nombre).touch()
    resultado = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8")
    assert resultado.returncode == 0
