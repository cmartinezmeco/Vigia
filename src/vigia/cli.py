"""Línea de comandos de Vigía.

  vigia detectar     detecta las anomalías diarias del reto en los datos reales (data/rbe) y escribe en outputs/
                     anomalias.csv (la entrega), alertas_web.csv, importancia_variables.csv, la aplicación web
                     y outputs/rbe/, lo que lee la API de vigia servir
  vigia evaluar      validación temporal: entrena hasta 09/2025 y mide en el último año con anomalías sintéticas
  vigia servir       arranca la aplicación web con lo ya calculado (con copilot de IA si hay clave configurada)
  vigia preguntar    pregunta en lenguaje natural sobre las alertas (copilot)

  vigia hoy          simula el cierre día a día, para backtesting      (simulacion.py)
  vigia entrega      genera anomalias.csv y lo valida                   (entrega.py)
  vigia banco        mide con anomalías inyectadas y métricas del reto  (banco.py)
  vigia calibrar     elige los umbrales con validación temporal        (calibrar.py)
  vigia tipos        cambios de nivel, de tendencia y de zona           (tipos.py)

Los cinco últimos los pone su módulo: `comando(cfg, args) -> int` y, si quiere opciones propias,
`argumentos(parser)`. Para completarlos no hay que tocar este fichero (docs/CONTRATO.md).
"""
from __future__ import annotations

import argparse
import importlib
import sys
import warnings
from datetime import date

from .config import RAIZ, cargar_config

# Comandos que viven en su propio módulo: nombre -> (módulo, ayuda, issue)
DIFERIDOS = {
    "hoy": ("simulacion", "Simula el cierre día a día (backtesting)", 39),
    "entrega": ("entrega", "Genera anomalias.csv y lo valida", 34),
    "banco": ("banco", "Mide con anomalías inyectadas y las métricas del reto", 32),
    "calibrar": ("calibrar", "Elige los umbrales con validación temporal", 33),
    "tipos": ("tipos", "Cambios de nivel, de tendencia y de zona además de los días atípicos", 103),
}


def _modulo(nombre: str):
    """El módulo de un comando diferido, o None si todavía no existe."""
    ruta = f"{__package__}.{nombre}"
    try:
        return importlib.import_module(ruta)
    except ModuleNotFoundError as e:
        if e.name != ruta:                                   # existe, pero le falta una dependencia
            raise
        return None


def _fecha(txt: str) -> str:
    try:
        return date.fromisoformat(txt).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"«{txt}» no es una fecha AAAA-MM-DD") from None


def _subcomandos_diferidos(sub, argv: list[str]) -> None:
    for nombre, (mod, ayuda, _) in DIFERIDOS.items():
        s = sub.add_parser(nombre, help=ayuda, description=ayuda)
        if nombre == "hoy":
            s.add_argument("--fecha", type=_fecha, default=None, help="AAAA-MM-DD (por defecto, el último día con datos)")
        elif nombre == "entrega":
            s.add_argument("--salida", default="outputs/rbe/anomalias.csv", help="fichero que se genera")
        elif nombre == "banco":
            s.add_argument("--semilla", type=int, default=7, help="misma semilla, mismo resultado")
        # El módulo solo se importa si se va a usar: arrancar los demás comandos no se vuelve más lento
        m = _modulo(mod) if nombre in argv else None
        if m is not None and hasattr(m, "argumentos"):
            m.argumentos(s)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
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
    dt.add_argument("--sin-modelo", action="store_true", help="solo la definición (regla), sin XGBoost (más rápido)")
    dt.add_argument("--umbral", type=float, default=None, help="veces la variabilidad propia (por defecto el de la definición)")
    sub.add_parser("ejecutar", help="Alias de detectar (con XGBoost y opciones por defecto)")
    ev = sub.add_parser("evaluar", help="Validación temporal con anomalías sintéticas (último año como test)")
    q = sub.add_parser("preguntar", help="Pregunta sobre las alertas")
    q.add_argument("pregunta")
    sv = sub.add_parser("servir", help="Arranca la aplicación web")
    sv.add_argument("--puerto", type=int, default=8000)
    sv.add_argument("--host", default="127.0.0.1", choices=["127.0.0.1"])
    _subcomandos_diferidos(sub, argv)
    a = p.parse_args(argv)
    if a.cmd in {"servir", "preguntar"}:
        from .genai import cargar_entorno_local
        cargar_entorno_local(RAIZ / ".env.local")
    cfg = cargar_config(a.config)

    if a.cmd in DIFERIDOS:
        modulo, _, issue = DIFERIDOS[a.cmd]
        m = _modulo(modulo)
        if m is None or not hasattr(m, "comando"):
            print(f"`vigia {a.cmd}` aún no está disponible: falta src/vigia/{modulo}.py (issue {issue}).", file=sys.stderr)
            return 1
        return m.comando(cfg, a)
    if a.cmd == "detectar":
        from . import reto
        datos = RAIZ / a.datos if not a.datos.startswith("/") else a.datos
        salida = RAIZ / a.salida if not a.salida.startswith("/") else a.salida
        reto.ejecutar(datos, salida, usar_modelo=not a.sin_modelo, umbral_z=a.umbral or reto.UMBRAL_Z, cfg=cfg)
        return 0
    if a.cmd == "ejecutar":
        from . import reto
        reto.ejecutar(RAIZ / "data" / "rbe", RAIZ / "outputs", cfg=cfg)
        return 0
    if a.cmd == "evaluar":
        from . import evaluar
        evaluar.evaluar(RAIZ / "data" / "rbe", RAIZ / "outputs")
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
            print("API disponible. Para cargar la interfaz ejecuta vigia detectar y reinicia vigia servir.")
        web.servir(rw, a.puerto, a.host, cfg=cfg)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
