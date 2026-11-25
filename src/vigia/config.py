"""Carga de configuración (YAML -> dict con acceso por atributo)."""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_POR_DEFECTO = RAIZ / "config" / "default.yaml"


class Cfg(dict):
    """dict con acceso por atributo: cfg.deteccion.z_puntual"""

    def __getattr__(self, k: str) -> Any:
        try:
            v = self[k]
        except KeyError as e:  # pragma: no cover
            raise AttributeError(k) from e
        return Cfg(v) if isinstance(v, dict) and not isinstance(v, Cfg) else v

    def __setattr__(self, k: str, v: Any) -> None:
        self[k] = v


def _envolver(d: Any) -> Any:
    if isinstance(d, dict):
        return Cfg({k: _envolver(v) for k, v in d.items()})
    return d


def _fusionar(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _fusionar(out[k], v)
        else:
            out[k] = v
    return out


def cargar_config(ruta: str | os.PathLike | None = None, **overrides: Any) -> Cfg:
    """Carga config/default.yaml y, encima, el YAML indicado y los overrides."""
    with open(CONFIG_POR_DEFECTO, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if ruta and Path(ruta).resolve() != CONFIG_POR_DEFECTO.resolve():
        with open(ruta, encoding="utf-8") as f:
            cfg = _fusionar(cfg, yaml.safe_load(f) or {})
    cfg = _fusionar(cfg, overrides)
    datos = (RAIZ / cfg["datos"]["dir"]).resolve()
    carpeta_rbe = (RAIZ / "data" / "rbe").resolve()
    if (ruta and Path(ruta).stem.casefold() == "rbe") or datos.is_relative_to(carpeta_rbe):
        cfg["salida"]["dir"] = "outputs/rbe"
    return _envolver(cfg)
