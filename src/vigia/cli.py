"""Línea de comandos de Vigía.

  vigia generar      genera el dataset sintético con etiquetas
  vigia ejecutar     detecta, prioriza, explica, evalúa y escribe las salidas
  vigia calibrar     ajusta umbrales por F1 con validación temporal (requiere etiquetas)
  vigia preguntar    pregunta en lenguaje natural sobre las alertas (copilot)
  vigia servir       arranca la aplicación web (con copilot de IA si hay clave configurada)
  vigia app          arranca la versión Streamlit (alternativa)
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import warnings

from .config import RAIZ, cargar_config


def main(argv: list[str] | None = None) -> int:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    # La consola de Windows usa cp1252 y no sabe escribir «→» ni «·»: sin esto, `vigia ejecutar` falla al informar
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="vigia", description="Vigía · radar de anomalías y cambios de tendencia en ventas")
    p.add_argument("--config", "-c", default=None, help="YAML de configuración (se superpone a config/default.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generar", help="Genera datos sintéticos")
    g.add_argument("--dir", default="data/sintetico")
    g.add_argument("--semilla", type=int, default=7)
    g.add_argument("--restaurantes", type=int, default=48)
    e = sub.add_parser("ejecutar", help="Ejecuta el pipeline completo")
    e.add_argument("--sin-panel", action="store_true")
    c = sub.add_parser("calibrar", help="Calibra umbrales por F1")
    c.add_argument("--guardar", default="config/calibrado.yaml")
    q = sub.add_parser("preguntar", help="Pregunta sobre las alertas")
    q.add_argument("pregunta")
    sv = sub.add_parser("servir", help="Arranca la aplicación web")
    sv.add_argument("--puerto", type=int, default=8000)
    sv.add_argument("--host", default="127.0.0.1")
    sub.add_parser("app", help="Arranca la app Streamlit")
    a = p.parse_args(argv)
    cfg = cargar_config(a.config)

    if a.cmd == "generar":
        from . import synth
        d = synth.generar(RAIZ / a.dir if not a.dir.startswith("/") else a.dir, semilla=a.semilla, n_restaurantes=a.restaurantes)
        print(f"Datos sintéticos en {a.dir}: {len(d['ventas']):,} filas de ventas · {len(d['restaurantes'])} restaurantes · "
              f"{len(d['etiquetas'])} anomalías etiquetadas")
        return 0
    if a.cmd == "ejecutar":
        from . import pipeline, report
        res = pipeline.ejecutar(cfg)
        out = pipeline.guardar(res)
        print(f"Tabla de alertas: {out / 'alertas.csv'}")
        if not a.sin_panel:
            print(f"Aplicación (abrir con doble clic): {report.generar_panel(res)}")
        return 0
    if a.cmd == "calibrar":
        from . import calibrar
        r = calibrar.calibrar(cfg)
        print(f"Umbrales calibrados en {calibrar.guardar(r, a.guardar)}: {r['cambios']}")
        print("Úsalos con:  vigia -c config/calibrado.yaml ejecutar")
        return 0
    if a.cmd == "preguntar":
        from . import genai, pipeline
        res = pipeline.ejecutar(cfg, verbose=False)
        r = genai.responder(a.pregunta, res.alertas, genai.crear_llm(cfg), int(cfg.genai.max_alertas_contexto))
        print(r["texto"])
        if r.get("aviso"):
            print(f"\n[{r['aviso']}]")
        return 0
    if a.cmd == "servir":
        from . import pipeline, web
        web.servir(pipeline.ejecutar(cfg, verbose=False), a.puerto, a.host)
        return 0
    if a.cmd == "app":
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(RAIZ / "app" / "streamlit_app.py")])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
