"""Línea de comandos de Vigía.

  vigia detectar     detecta las anomalías diarias del reto en los datos reales (data/rbe) y escribe en outputs/
                     anomalias.csv (la entrega), alertas_web.csv, importancia_variables.csv y la aplicación web
  vigia evaluar      mide la calidad del detector sin etiquetas (anomalías inyectadas, error de previsión, sospechosos)
  vigia servir       arranca la aplicación web con lo ya calculado (con copilot de IA si hay clave configurada)
  vigia preguntar    pregunta en lenguaje natural sobre las alertas (copilot)
"""
from __future__ import annotations

import argparse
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
    dt = sub.add_parser("detectar", help="Detecta las anomalías diarias del reto (datos reales)")
    dt.add_argument("--datos", default="data/rbe", help="carpeta con ventas_diarias.csv, restaurantes.csv y calendario.csv")
    dt.add_argument("--salida", default="outputs")
    dt.add_argument("--sin-modelo", action="store_true", help="solo la referencia estadística, sin XGBoost (más rápido)")
    dt.add_argument("--umbral", type=float, default=5.0, help="desviación mínima en unidades de variabilidad propia")
    sub.add_parser("ejecutar", help="Alias de detectar (con XGBoost y opciones por defecto)")
    ev = sub.add_parser("evaluar", help="Mide la calidad del detector sin etiquetas")
    ev.add_argument("--sin-modelo", action="store_true", help="solo el método estadístico (rápido)")
    ev.add_argument("--umbral", type=float, default=5.0)
    q = sub.add_parser("preguntar", help="Pregunta sobre las alertas")
    q.add_argument("pregunta")
    sv = sub.add_parser("servir", help="Arranca la aplicación web")
    sv.add_argument("--puerto", type=int, default=8000)
    sv.add_argument("--host", default="127.0.0.1")
    a = p.parse_args(argv)
    cfg = cargar_config(a.config)

    if a.cmd == "detectar":
        from . import reto
        datos = RAIZ / a.datos if not a.datos.startswith("/") else a.datos
        salida = RAIZ / a.salida if not a.salida.startswith("/") else a.salida
        reto.ejecutar(datos, salida, usar_modelo=not a.sin_modelo, umbral_z=a.umbral, cfg=cfg)
        return 0
    if a.cmd == "ejecutar":
        from . import reto
        reto.ejecutar(RAIZ / "data" / "rbe", RAIZ / "outputs", cfg=cfg)
        return 0
    if a.cmd == "evaluar":
        from . import evaluar
        evaluar.evaluar(RAIZ / "data" / "rbe", RAIZ / "outputs", usar_modelo=not a.sin_modelo, umbral_z=a.umbral)
        return 0
    if a.cmd == "preguntar":
        from . import genai, reto_web
        rw = reto_web.cargar(RAIZ / "outputs", cfg)
        if rw is None:
            print("No hay resultados todavía. Ejecuta primero:  vigia detectar")
            return 1
        r = genai.responder(a.pregunta, rw.alertas, genai.crear_llm(cfg), int(cfg.genai.max_alertas_contexto))
        print(r["texto"])
        if r.get("aviso"):
            print(f"\n[{r['aviso']}]")
        return 0
    if a.cmd == "servir":
        from . import reto_web, web
        rw = reto_web.cargar(RAIZ / "outputs", cfg)
        if rw is None:
            print("No hay resultados todavía. Ejecuta primero:  vigia detectar")
            return 1
        web.servir(rw, a.puerto, a.host)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
