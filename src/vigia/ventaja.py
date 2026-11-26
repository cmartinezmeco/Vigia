"""Cuántos días antes avisa Vigía de un cambio sostenido que una revisión semanal, y cuánto dinero hay en juego.

    vigia tipos --ventaja        # -> outputs/rbe/ventaja.json (fuera de git) y el resumen por pantalla

La comparación es con una **revisión semanal** como la que haría un responsable sin Vigía: cada domingo mira la semana
cerrada (lunes a domingo) de cada local y canal frente a lo habitual, y le salta el aviso cuando el local lleva
`semanas` semanas seguidas fuera del `umbral_pct`, en el mismo sentido. Para no favorecer a Vigía, esa revisión usa
el mismo «lo habitual» que Vigía (con el calendario, la red y la estacionalidad propia ya descontados): en la
realidad compararía con el año pasado o con semanas previas, y avisaría más tarde o con más ruido.

Se mide de dos maneras:

1. **Datos reales.** Para cada cambio de nivel o de tendencia (fuera de un movimiento de zona), los días entre el
   aviso de Vigía y el de la revisión semanal, y los euros acumulados frente a lo habitual en ese tiempo. Sin
   etiquetas: es lo que ganaría negocio si esos cambios son reales.
2. **Banco** (los escalones y rampas de `vigia tipos --banco`, con inicio conocido): retraso de cada uno desde el
   inicio real y euros inyectados acumulados entre los dos avisos.

Y el ruido de la regla semanal: cuántos avisos daría por serie y año en los datos sin tocar, frente a los de Vigía.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import tipos
from .config import Cfg


# ------------------------------------------------------------------ revisión semanal
def semanas(V: np.ndarray, E: np.ndarray, fechas: pd.DatetimeIndex, minimo: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """Índice del domingo que cierra cada semana y desviación de la semana frente a lo habitual, (W,) y (W, S).
    Solo cuentan los días con ventas y con lo habitual; una semana con menos de `minimo` días así no se evalúa."""
    fin = np.where(fechas.dayofweek.to_numpy() == 6)[0]
    fin = fin[fin >= 6]
    ok = np.isfinite(V) & np.isfinite(E)
    acum = lambda M: np.vstack([np.zeros((1, M.shape[1])), np.cumsum(M, axis=0)])
    cv, ce, cn = acum(np.where(ok, V, 0.0)), acum(np.where(ok, E, 0.0)), acum(ok.astype(float))
    sv, se, sn = (c[fin + 1] - c[fin - 6] for c in (cv, ce, cn))
    with np.errstate(divide="ignore", invalid="ignore"):
        dev = np.where((sn >= minimo) & (se > 0), sv / se - 1, np.nan)
    return fin, dev


def avisos_semanales(dev: np.ndarray, umbral: float, seguidas: int) -> np.ndarray:
    """(W, S) con +1 o −1 la semana en que salta el aviso (la `seguidas`-ésima seguida fuera del umbral), 0 si no."""
    sg = np.where(dev >= umbral, 1, np.where(dev <= -umbral, -1, 0))
    racha = np.zeros_like(sg)
    for w in range(len(sg)):
        prev = racha[w - 1] if w else np.zeros(sg.shape[1], dtype=sg.dtype)
        racha[w] = np.where(sg[w] == 0, 0, np.where(np.sign(prev) == sg[w], prev + sg[w], sg[w]))
    return np.where(np.abs(racha) == seguidas, np.sign(racha), 0)


def primer_aviso(av: np.ndarray, fin: np.ndarray, j: int, signo: int, desde: int, hasta: int) -> int | None:
    """Día del primer aviso semanal del signo dado en la serie j entre `desde` y `hasta` (índices de día)."""
    w = np.where((av[:, j] == signo) & (fin >= desde) & (fin <= hasta))[0]
    return int(fin[w[0]]) if len(w) else None


def _resumen(dias: list, euros: list, sin_semana: int, n: int) -> dict:
    d, e = np.array(dias, dtype=float), np.array(euros, dtype=float)
    return {"cambios": n, "la_semana_no_lo_ve": sin_semana,
            "comparados": int(len(d)),
            "vigia_antes_pct": round(float((d > 0).mean()) * 100, 1) if len(d) else None,
            "dias_ventaja_mediana": float(np.median(d)) if len(d) else None,
            "dias_ventaja_p25": float(np.percentile(d, 25)) if len(d) else None,
            "dias_ventaja_p75": float(np.percentile(d, 75)) if len(d) else None,
            "euros_en_juego_mediana": round(float(np.median(e))) if len(e) else None,
            "euros_en_juego_total": round(float(e.sum())) if len(e) else None}


# ------------------------------------------------------------------ datos reales
def en_datos(tabla: pd.DataFrame, panel, esp: np.ndarray, aj, umbral: float, seguidas: int) -> dict:
    """Ventaja de Vigía sobre la revisión semanal en los cambios de los datos, por tipo.
    Euros en juego: desviación frente a lo habitual acumulada entre los dos avisos, en valor absoluto."""
    fin, dev = semanas(panel.V, np.where(np.isfinite(aj.z_lento), esp, np.nan), panel.fechas)
    av = avisos_semanales(dev, umbral, seguidas)
    f = {x: t for t, x in enumerate(panel.fechas.strftime("%Y-%m-%d"))}
    col = {sid: j for j, sid in enumerate(panel.series.restaurante_id + "|" + panel.series.canal)}
    out = {}
    for t in ("cambio_nivel", "cambio_tendencia"):
        x = tabla[(tabla.tipo_alerta == t) & ~tabla.en_zona.astype(bool)]
        dias, euros, sin = [], [], 0
        for a in x.itertuples(index=False):
            j, sg = col[f"{a.restaurante_id}|{a.canal}"], (1 if a.direccion == "subida" else -1)
            t_ini, t_det, t_fin = f[a.fecha_inicio], f[a.fecha_aviso], f[a.fecha_fin]
            # la revisión semanal tiene hasta 4 semanas más que el cambio para verlo
            ts = primer_aviso(av, fin, j, sg, t_ini, min(len(panel.fechas) - 1, t_fin + 28))
            if ts is None:
                sin += 1
                continue
            dias.append(ts - t_det)
            a0, a1 = sorted((t_det, ts))
            v, e = panel.V[a0 + 1:a1 + 1, j], esp[a0 + 1:a1 + 1, j]
            ok = np.isfinite(v) & np.isfinite(e)
            euros.append(abs(float((v[ok] - e[ok]).sum())) * (1 if ts > t_det else -1))
        out[t] = _resumen(dias, euros, sin, len(x))
    return out


# ------------------------------------------------------------------ banco
class Banco:
    """Los cambios inyectados del banco (`vigia tipos --banco`, misma semilla) y cuándo los avisa Vigía.
    Se prepara una vez y se compara con varias revisiones semanales."""

    def __init__(self, cfg: Cfg, panel, aj, semilla: int, n: int):
        rng = np.random.default_rng(semilla)
        self.panel = panel
        self.corr, self.esp = tipos.sin_estacionalidad(aj, cfg.tipos)
        self.V, self.claves = tipos.inyectar_cambios(cfg, panel, rng, n)
        corr_i, esp_i = tipos.ajuste_inyectado(cfg, panel, self.V)
        d = tipos._parametros(cfg)
        js = [k["j"] for k in self.claves]
        base, det = tipos.episodios_cambio(self.corr, d, js), tipos.episodios_cambio(corr_i, d, js)
        self.dias = int(cfg.tipos.banco.dias)
        self.E_i = np.where(np.isfinite(corr_i.z_lento), esp_i, np.nan)
        self.E_0 = np.where(np.isfinite(self.corr.z_lento), self.esp, np.nan)
        self.tv = []
        for k in self.claves:
            j, sg, t0 = k["j"], k["signo"], k["t0"]
            b = base[base.j == j]
            x = det[(det.j == j) & (det.signo == sg) & (det.t_det >= t0) & (det.t_det < t0 + self.dias)]
            x = x[[not ((b.signo == r.signo) & (b.t_ini <= r.t_fin) & (b.t_fin >= r.t_ini)).any() for r in x.itertuples()]]
            self.tv.append(int(x.t_det.min()) if len(x) else None)

    def comparar(self, umbral: float, seguidas: int) -> dict:
        """Retraso de Vigía y de la revisión semanal desde el inicio real, y euros inyectados entre los dos avisos."""
        fin, dev = semanas(self.V, self.E_i, self.panel.fechas)
        av = avisos_semanales(dev, umbral, seguidas)
        fin0, dev0 = semanas(self.panel.V, self.E_0, self.panel.fechas)
        av0 = avisos_semanales(dev0, umbral, seguidas)
        filas = []
        for k, tv in zip(self.claves, self.tv):
            j, sg, t0 = k["j"], k["signo"], k["t0"]
            ts = primer_aviso(av, fin, j, sg, t0, t0 + self.dias - 1)
            # fuera lo que la regla semanal ya avisaba sin inyectar
            if ts is not None and primer_aviso(av0, fin0, j, sg, ts, ts) is not None:
                ts = None
            euros = None
            if tv is not None and ts is not None:
                a0, a1 = sorted((tv, ts))
                euros = abs(float(np.nansum(self.V[a0 + 1:a1 + 1, j] - self.panel.V[a0 + 1:a1 + 1, j]))) * (1 if ts > tv else -1)
            filas.append({"forma": k["forma"], "vigia": tv - t0 if tv is not None else None,
                          "semana": ts - t0 if ts is not None else None, "euros": euros})
        r = pd.DataFrame(filas)
        out = {}
        for forma in ("escalon", "rampa"):
            g = r[r.forma == forma]
            ambos = g.dropna(subset=["vigia", "semana"])
            dif = (ambos.semana - ambos.vigia).to_numpy(dtype=float)
            out[forma] = {
                "n": int(len(g)),
                "detecta_vigia_pct": round(float(g.vigia.notna().mean()) * 100, 1),
                "detecta_semana_pct": round(float(g.semana.notna().mean()) * 100, 1),
                "retraso_vigia_mediana": float(g.vigia.median()) if g.vigia.notna().any() else None,
                "retraso_semana_mediana": float(g.semana.median()) if g.semana.notna().any() else None,
                "comparados": int(len(ambos)),
                "vigia_antes_pct": round(float((dif > 0).mean()) * 100, 1) if len(dif) else None,
                "dias_ventaja_mediana": float(np.median(dif)) if len(dif) else None,
                "euros_en_juego_mediana": round(float(np.median(ambos.euros))) if len(ambos) else None,
            }
        return out


def ruido_semanal(panel, aj, esp: np.ndarray, umbral: float, seguidas: int) -> float:
    """Avisos de la revisión semanal por serie y año en los datos sin tocar (comparable a los cambios de Vigía)."""
    fin, dev = semanas(panel.V, np.where(np.isfinite(aj.z_lento), esp, np.nan), panel.fechas)
    av = avisos_semanales(dev, umbral, seguidas)
    anos = float(np.isfinite(dev).sum()) * 7 / 365.0
    return round(float((av != 0).sum()) / max(anos, 1e-9), 3)


# ------------------------------------------------------------------ todo junto
def medir(cfg: Cfg, tabla: pd.DataFrame, semilla: int = 7) -> dict:
    """La revisión semanal típica de la configuración y, para 1, 2 y 3 semanas seguidas, la que da el mismo número de
    avisos que Vigía (la comparación justa: avisar antes a costa de muchos más avisos no es mejor)."""
    c = cfg.tipos.ventaja
    panel, aj, _ = tipos.ajuste(cfg)
    corr, esp = tipos.sin_estacionalidad(aj, cfg.tipos)
    anos = max(float(np.isfinite(corr.z_lento).sum()) / 365.0, 1e-9)
    ruido_vigia = round(len(tipos.episodios_cambio(corr, tipos._parametros(cfg))) / anos, 3)
    banco = Banco(cfg, panel, aj, semilla, int(c.banco_n))

    def comparar(u: float, k: int, motivo: str) -> dict:
        return {"motivo": motivo, "umbral_pct": round(u, 3), "semanas_seguidas": k,
                "avisos_semanales_por_serie_y_ano": ruido_semanal(panel, corr, esp, u, k),
                "datos": en_datos(tabla, panel, esp, corr, u, k), "banco": banco.comparar(u, k)}

    revisiones = [comparar(float(c.umbral_pct), int(c.semanas), "revisión semanal típica")]
    rejilla = np.arange(float(c.rejilla_desde), float(c.rejilla_hasta) + 1e-9, float(c.rejilla_paso))
    for k in (1, 2, 3):
        u = min(rejilla, key=lambda x: abs(ruido_semanal(panel, corr, esp, x, k) - ruido_vigia))
        revisiones.append(comparar(float(u), k, "mismo número de avisos que Vigía"))
    return {"vigia_cambios_por_serie_y_ano": ruido_vigia, "revisiones": revisiones}
