"""El notebook de Databricks es Python válido, solo llama a `vigia` y al validador, y no lleva claves ni rutas fijas."""
import re
from pathlib import Path

NB = Path(__file__).resolve().parents[1] / "notebooks" / "vigia_databricks.py"


def test_notebook_de_databricks():
    fuente = NB.read_text(encoding="utf-8")
    compile(fuente, str(NB), "exec")
    assert fuente.startswith("# Databricks notebook source")
    assert '"-m", "vigia.cli"' in fuente and '"detectar"' in fuente
    assert "from vigia" not in fuente and "import vigia" not in fuente        # sin lógica propia: todo por el CLI
    for widget in ("ruta_repo", "ruta_datos", "ruta_salida", "ruta_validador"):
        assert f'dbutils.widgets.text("{widget}"' in fuente
    assert not re.search(r"(api[_-]?key|token|secret|password)\s*=", fuente, re.IGNORECASE)
