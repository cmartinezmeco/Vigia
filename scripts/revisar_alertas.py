"""Contrasta las primeras alertas de la entrega con referencias independientes (issue #35).

Solo lee: no modifica la entrega. La hoja con una fila por alerta se guarda en `outputs/rbe/`, que no se sube;
por pantalla salen solo recuentos agregados, que son lo único que va a `docs/REVISION_ALERTAS.md`.

    python scripts/revisar_alertas.py -c config/rbe.yaml

Criterios (umbrales en el bloque `revision` de la configuración), en este orden de precedencia:
- Problema de datos: casi sin tickets junto a un día sin registro o cerca de la apertura o el cierre, o un ticket
  medio incompatible con el habitual.
- Canal pequeño: lo esperado del canal es demasiado bajo para que la desviación pese.
- Día compartido: hay aviso de red ese día en su comunidad o en España, o se desvía a la vez una parte grande de
  los locales de su comunidad.
- Explicada por calendario: día especial en su provincia y la misma fecha de años anteriores ya se desvió igual.
- Clara: la referencia independiente confirma la desviación y no se repite en las fechas de años anteriores.
- Dudosa: el resto.
"""
from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vigia.config import cargar_config  # noqa: E402

CATEGORIAS = ["Clara", "Dudosa", "Explicada por calendario", "Día compartido", "Canal pequeño", "Problema de datos"]
CANALES = ("sala", "domicilio", "autoking")


def _clave(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return sin_tildes.strip().casefold().replace(" ", "-")


class Contexto:
    def __init__(self, datos: Path, alertas: pd.DataFrame, avisos: pd.DataFrame, p) -> None:
        self.p = p
        ventas = pd.read_csv(datos / "ventas_diarias.csv", parse_dates=["fecha"])
        self.rest = pd.read_csv(datos / "restaurantes.csv", parse_dates=["primera_venta", "ultima_venta"])
        cal = pd.read_csv(datos / "calendario.csv", parse_dates=["fecha"])
        cal["especial"] = (
            cal["tipo_festivo"].notna() | cal["fecha_especial"].notna()
            | cal[["vispera_festivo", "post_festivo", "puente", "navidad", "semana_santa"]].eq(1).any(axis=1)
        )
        self.cal_prov = cal.set_index(["provincia", "fecha"])["especial"].to_dict()
        self.cal_nac = (cal.groupby("fecha")["especial"].mean() > 0.5).to_dict()
        self.series = {k: g.set_index("fecha")[["ventas", "tickets"]]
                       for k, g in ventas.groupby(["restaurante_id", "canal"])}
        con_ccaa = alertas.merge(self.rest[["restaurante_id", "comunidad_autonoma"]], on="restaurante_id", how="left")
        self.mismo_dia = con_ccaa.groupby(["comunidad_autonoma", "fecha", "tipo"])["restaurante_id"].nunique().to_dict()
        self.locales_ccaa = self.rest.groupby("comunidad_autonoma")["restaurante_id"].nunique().to_dict()
        sentido = {"caen": "caida", "suben": "subida"}
        self.avisos = {(_clave(a.ambito), a.fecha, sentido.get(a.sentido, a.sentido)) for a in avisos.itertuples()}

    def especial(self, prov, f) -> bool:
        if isinstance(prov, str) and (prov, f) in self.cal_prov:
            return bool(self.cal_prov[(prov, f)])
        return bool(self.cal_nac.get(f, False))

    def serie(self, rid: str, canal: str) -> pd.DataFrame:
        return self.series.get((rid, canal), pd.DataFrame(columns=["ventas", "tickets"]))

    def referencia(self, s: pd.DataFrame, prov, f, metrica: str) -> float:
        """Mediana del mismo día de la semana en las semanas previas, sin días especiales."""
        vals = []
        for k in range(1, self.p.semanas_referencia + 5):
            g = f - pd.Timedelta(weeks=k)
            if g in s.index and not self.especial(prov, g):
                vals.append(s.at[g, metrica])
            if len(vals) == self.p.semanas_referencia:
                break
        return float(np.median(vals)) if len(vals) >= self.p.min_semanas_referencia else np.nan

    def desvio(self, s: pd.DataFrame, prov, f, metrica: str) -> float:
        if f not in s.index:
            return np.nan
        ref = self.referencia(s, prov, f, metrica)
        return s.at[f, metrica] / ref - 1 if ref and ref > 0 else np.nan


def revisar(x, ctx: Contexto) -> dict:
    p = ctx.p
    rid, canal, f, prov, m = x.restaurante_id, x.canal, x.fecha, x.provincia, x.metrica
    sentido = -1 if x.tipo == "caida" else 1
    misma = lambda d: pd.notna(d) and d * sentido > p.desvio_relevante  # noqa: E731
    s = ctx.serie(rid, canal)

    dev_ref = ctx.desvio(s, prov, f, m)
    otros = [ctx.desvio(ctx.serie(rid, c), prov, f, "ventas") for c in CANALES if c != canal]
    otros = [d for d in otros if pd.notna(d)]
    contiguos = [ctx.desvio(s, prov, f + pd.Timedelta(days=d), m) for d in (-2, -1, 1, 2)]
    previos = [ctx.desvio(s, prov, f - pd.Timedelta(weeks=k), m) for k in p.semanas_anos_previos]
    previos = [d for d in previos if pd.notna(d)]

    es_especial = ctx.especial(prov, f)
    n_ccaa = ctx.mismo_dia.get((x.comunidad_autonoma, f, x.tipo), 0)
    tot_ccaa = ctx.locales_ccaa.get(x.comunidad_autonoma, 0)
    aviso = any((amb, f, x.tipo) in ctx.avisos for amb in (_clave(x.comunidad_autonoma), "espana"))
    borde = (pd.notna(x.primera_venta) and (f - x.primera_venta).days < p.dias_desde_apertura) or \
            (pd.notna(x.ultima_venta) and (x.ultima_venta - f).days < p.dias_hasta_cierre)
    hueco = any((f + pd.Timedelta(days=d)) not in s.index for d in (-1, 1))
    tm = x.ventas / x.tickets if x.tickets else np.nan
    tm_esp = x.ventas_esperadas / x.tickets_esperados if x.tickets_esperados else np.nan
    tm_raro = pd.notna(tm) and pd.notna(tm_esp) and not (1 / p.ratio_ticket_medio < tm / tm_esp < p.ratio_ticket_medio)

    if (x.tickets <= p.max_tickets_datos and x.tipo == "caida" and (hueco or borde)) or tm_raro:
        cat = "Problema de datos"
    elif x.ventas_esperadas < p.min_ventas_esperadas or x.tickets_esperados < p.min_tickets_esperados:
        cat = "Canal pequeño"
    elif aviso or (tot_ccaa >= p.min_locales_comunidad and n_ccaa / tot_ccaa >= p.parte_comunidad):
        cat = "Día compartido"
    elif es_especial and any(misma(d) for d in previos):
        cat = "Explicada por calendario"
    elif misma(dev_ref) and not any(misma(d) for d in previos):
        cat = "Clara"
    else:
        cat = "Dudosa"

    return dict(
        puesto=x.puesto, restaurante_id=rid, canal=canal, fecha=f.date(), tipo=x.tipo, metrica=m,
        probabilidad=x.probabilidad, desviacion_pct=x.desviacion_pct,
        desvio_referencia_pct=round(100 * dev_ref, 1) if pd.notna(dev_ref) else np.nan,
        dia_especial=es_especial, otros_canales=len(otros), otros_canales_igual=sum(map(misma, otros)),
        contiguos_igual=sum(map(misma, contiguos)), anos_previos=len(previos),
        anos_previos_igual=sum(map(misma, previos)), comunidad_igual=n_ccaa, comunidad_locales=tot_ccaa,
        aviso_red=aviso, cerca_apertura_cierre=borde, dia_sin_registro_al_lado=hueco,
        local_entero=bool(otros) and all(misma(d) for d in otros), tickets=x.tickets,
        ventas_esperadas=x.ventas_esperadas, categoria=cat,
    )


def episodios(h: pd.DataFrame, dias: int) -> pd.Series:
    h = h.sort_values(["restaurante_id", "canal", "fecha"])
    f = pd.to_datetime(h["fecha"])
    nuevo = (h.restaurante_id != h.restaurante_id.shift()) | (h.canal != h.canal.shift()) | (f.diff().dt.days > dias)
    return nuevo.cumsum().reindex(h.index)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", "-c", default=None, help="YAML que se superpone a config/default.yaml")
    ap.add_argument("--alertas", default="outputs/anomalias.csv", help="entrega que se revisa")
    ap.add_argument("--avisos", default="outputs/avisos_red.csv", help="avisos de días compartidos")
    ap.add_argument("--hoja", default="outputs/rbe/revision_alertas.csv", help="hoja local (no se sube)")
    a = ap.parse_args()

    cfg = cargar_config(a.config)
    p = cfg.revision
    alertas = pd.read_csv(RAIZ / a.alertas, parse_dates=["fecha"])
    # anomalias.csv usa los nombres de la entrega (magnitud, ventas_referencia…): aquí, los del código
    from vigia.reto import NOMBRES_ENTREGA  # noqa: E402
    alertas = alertas.rename(columns={v: k for k, v in NOMBRES_ENTREGA.items()})
    avisos = pd.read_csv(RAIZ / a.avisos, parse_dates=["fecha"])
    ctx = Contexto(RAIZ / cfg.datos.dir, alertas, avisos, p)

    top = alertas.head(p.top).drop(columns=["provincia", "comunidad", "comunidad_autonoma"], errors="ignore")
    top["puesto"] = np.arange(1, len(top) + 1)
    top = top.merge(ctx.rest[["restaurante_id", "comunidad_autonoma", "provincia", "primera_venta", "ultima_venta"]],
                    on="restaurante_id", how="left")
    hoja = pd.DataFrame([revisar(x, ctx) for x in top.itertuples()])
    hoja["episodio"] = episodios(hoja, p.dias_episodio)
    salida = RAIZ / a.hoja
    salida.parent.mkdir(parents=True, exist_ok=True)
    hoja.to_csv(salida, index=False)

    # Por pantalla, solo agregados
    n = len(hoja)
    print(f"Revisadas: {n} primeras alertas de {len(alertas):,} · hoja local en {a.hoja}\n")
    print("| Clasificación | Alertas |\n|---|---:|")
    for c in CATEGORIAS:
        print(f"| {c} | {int((hoja.categoria == c).sum())} |")
    print(f"| Total | {n} |\n")
    print(pd.crosstab(hoja.categoria, [hoja.canal]).to_string(), "\n")
    print(pd.crosstab(hoja.categoria, [hoja.tipo]).to_string(), "\n")
    sentido = np.where(hoja.tipo == "caida", -1, 1)
    empate = alertas["score"] >= alertas["score"].iloc[p.top - 1]
    print(f"La referencia independiente confirma la desviación: {int((hoja.desvio_referencia_pct * sentido > 100 * p.desvio_relevante).sum())}")
    print(f"Episodios distintos: {hoja.episodio.nunique()} (locales {hoja.restaurante_id.nunique()})")
    print(f"Con algún día contiguo desviado igual: {int((hoja.contiguos_igual > 0).sum())}")
    print(f"Todo el local se desvía igual: {int(hoja.local_entero.sum())}")
    print(f"Con fechas de años anteriores: {int((hoja.anos_previos > 0).sum())} · "
          f"desviadas igual: {int((hoja.anos_previos_igual > 0).sum())}")
    print(f"Día especial: {int(hoja.dia_especial.sum())} · aviso de red: {int(hoja.aviso_red.sum())} · "
          f"con tickets ≤ {p.max_tickets_datos}: {int((hoja.tickets <= p.max_tickets_datos).sum())}")
    print(f"Alertas con la misma puntuación o más que la del puesto {p.top}: {int(empate.sum())}")


if __name__ == "__main__":
    main()
