"""Generador de datos sintéticos con la forma del dataset descrito por RBE.

Sirve para desarrollar y evaluar el pipeline ANTES de recibir los datos reales:
produce ventas por restaurante·fecha·canal, calendario, maestro de restaurantes y,
sobre todo, un fichero de etiquetas con las anomalías inyectadas (verdad terreno).

Lo que NO es anomalía y el detector debe ignorar: estacionalidad semanal y anual,
festivos, vacaciones escolares, eventos, campañas, tendencia propia de cada local,
aperturas/cierres y movimientos comunes del mercado (p. ej. meteorología).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

CANALES = ["Sala", "Para llevar", "Drive", "Delivery"]

# Perfil semanal por canal (lunes..domingo), relativo a la media
DOW = {
    "Sala": [0.82, 0.84, 0.88, 0.93, 1.12, 1.28, 1.13],
    "Para llevar": [0.88, 0.89, 0.92, 0.96, 1.10, 1.17, 1.08],
    "Drive": [0.86, 0.87, 0.90, 0.95, 1.10, 1.20, 1.12],
    "Delivery": [0.80, 0.80, 0.85, 0.92, 1.18, 1.25, 1.20],
}
# Efectos (log) de calendario por canal
EF_FESTIVO = {"Sala": 0.16, "Para llevar": 0.08, "Drive": 0.10, "Delivery": 0.12}
EF_NO_LECTIVO = {"Sala": 0.07, "Para llevar": 0.04, "Drive": 0.06, "Delivery": -0.03}
EF_EVENTO = {"Sala": -0.10, "Para llevar": 0.02, "Drive": -0.04, "Delivery": 0.22}
# Sensibilidad de cada canal al factor de mercado (lluvia: menos sala, más delivery)
CARGA_MERCADO = {"Sala": 1.0, "Para llevar": 0.8, "Drive": 0.5, "Delivery": -0.7}

TICKET_MEDIO = {"Burger King": 11.5, "Popeyes": 12.8, "Tim Hortons": 7.4}
TM_CANAL = {"Sala": 1.0, "Para llevar": 0.95, "Drive": 1.12, "Delivery": 1.75}

PROVINCIAS = {
    "ES": [("Madrid", "Centro"), ("Barcelona", "Este"), ("Valencia", "Este"), ("Sevilla", "Sur"),
           ("Málaga", "Sur"), ("Bilbao", "Norte"), ("Zaragoza", "Norte"), ("A Coruña", "Norte")],
    "PT": [("Lisboa", "Centro"), ("Porto", "Norte"), ("Faro", "Sur")],
    "IT": [("Milano", "Norte"), ("Roma", "Centro"), ("Napoli", "Sur")],
}
TIPOLOGIAS = ["Free standing", "Centro comercial", "Calle", "Estación"]
# Reparto de tickets por canal según tipología (Drive solo en free standing)
MIX = {
    "Free standing": {"Sala": 0.34, "Para llevar": 0.12, "Drive": 0.36, "Delivery": 0.18},
    "Centro comercial": {"Sala": 0.62, "Para llevar": 0.22, "Delivery": 0.16},
    "Calle": {"Sala": 0.44, "Para llevar": 0.22, "Delivery": 0.34},
    "Estación": {"Sala": 0.48, "Para llevar": 0.44, "Delivery": 0.08},
}

FESTIVOS_FIJOS = {
    "ES": [(1, 1, "Año Nuevo"), (1, 6, "Reyes"), (5, 1, "Día del Trabajo"), (8, 15, "Asunción"),
           (10, 12, "Fiesta Nacional"), (11, 1, "Todos los Santos"), (12, 6, "Constitución"),
           (12, 8, "Inmaculada"), (12, 25, "Navidad")],
    "PT": [(1, 1, "Ano Novo"), (4, 25, "Dia da Liberdade"), (5, 1, "Dia do Trabalhador"),
           (6, 10, "Dia de Portugal"), (8, 15, "Assunção"), (10, 5, "República"),
           (11, 1, "Todos os Santos"), (12, 1, "Restauração"), (12, 8, "Imaculada"), (12, 25, "Natal")],
    "IT": [(1, 1, "Capodanno"), (1, 6, "Epifania"), (4, 25, "Liberazione"), (5, 1, "Festa del Lavoro"),
           (6, 2, "Festa della Repubblica"), (8, 15, "Ferragosto"), (11, 1, "Ognissanti"),
           (12, 8, "Immacolata"), (12, 25, "Natale"), (12, 26, "Santo Stefano")],
}
# Semana Santa (viernes santo / lunes de Pascua) de los años cubiertos
FESTIVOS_MOVILES = {
    "ES": ["2025-04-18", "2026-04-03"], "PT": ["2025-04-18", "2026-04-03"],
    "IT": ["2025-04-21", "2026-04-06"],
}
EVENTOS = ["2025-05-31", "2025-06-08", "2026-05-30", "2026-06-11", "2026-06-15", "2026-07-19"]


def _calendario(fechas: pd.DatetimeIndex, marcas_por_pais: dict, rng) -> pd.DataFrame:
    filas = []
    for pais, marcas in marcas_por_pais.items():
        fest = {}
        for anio in sorted(set(fechas.year)):
            for m, d, nombre in FESTIVOS_FIJOS[pais]:
                fest[pd.Timestamp(anio, m, d)] = nombre
        for f in FESTIVOS_MOVILES[pais]:
            fest[pd.Timestamp(f)] = "Semana Santa"
        md = fechas.month * 100 + fechas.day
        no_lectivo = ((md >= 623) & (md <= 908)) | (md >= 1223) | (md <= 107)
        for f in FESTIVOS_MOVILES[pais]:
            f = pd.Timestamp(f)
            no_lectivo |= (fechas >= f - pd.Timedelta(days=5)) & (fechas <= f + pd.Timedelta(days=3))
        evento = fechas.isin(pd.to_datetime(EVENTOS))
        for marca in marcas:
            camp = np.zeros(len(fechas), dtype=int)
            nombre_camp = np.array([""] * len(fechas), dtype=object)
            t = int(rng.integers(10, 40))
            n = 1
            while t < len(fechas) - 21:
                dur = int(rng.integers(14, 24))
                camp[t:t + dur] = 1
                nombre_camp[t:t + dur] = f"Campaña {marca.split()[0]} {n:02d}"
                t += dur + int(rng.integers(35, 70))
                n += 1
            filas.append(pd.DataFrame({
                "fecha": fechas, "pais": pais, "marca": marca,
                "dia_semana": fechas.dayofweek + 1,
                "festivo": [int(f in fest) for f in fechas],
                "nombre_festivo": [fest.get(f, "") for f in fechas],
                "no_lectivo": no_lectivo.astype(int),
                "evento": evento.astype(int),
                "campania": camp, "nombre_campania": nombre_camp,
            }))
    return pd.concat(filas, ignore_index=True)


def _restaurantes(n: int, fechas: pd.DatetimeIndex, rng) -> pd.DataFrame:
    filas = []
    for i in range(n):
        u = rng.random()
        if u < 0.68:
            marca, pais = "Burger King", rng.choice(["ES", "PT", "IT"], p=[0.62, 0.23, 0.15])
        elif u < 0.88:
            marca, pais = "Popeyes", rng.choice(["ES", "IT"], p=[0.8, 0.2])
        else:
            marca, pais = "Tim Hortons", "ES"
        prov, zona = PROVINCIAS[pais][int(rng.integers(len(PROVINCIAS[pais])))]
        tipologia = rng.choice(TIPOLOGIAS, p=[0.4, 0.3, 0.22, 0.08])
        sigla = {"Burger King": "BK", "Popeyes": "PLK", "Tim Hortons": "TH"}[marca]
        filas.append({
            "restaurante_id": f"R{i + 1:03d}", "nombre": f"{sigla} {prov} {i + 1:03d}",
            "marca": marca, "pais": pais, "provincia": prov, "zona": zona, "tipologia": tipologia,
            "fecha_apertura": pd.NaT, "fecha_cierre": pd.NaT,
        })
    df = pd.DataFrame(filas)
    # Dos aperturas a mitad de histórico y un cierre definitivo (no son anomalías)
    idx = rng.choice(n, size=3, replace=False)
    df.loc[idx[0], "fecha_apertura"] = fechas[int(len(fechas) * 0.35)]
    df.loc[idx[1], "fecha_apertura"] = fechas[int(len(fechas) * 0.55)]
    df.loc[idx[2], "fecha_cierre"] = fechas[int(len(fechas) * 0.80)]
    return df


def generar(dir_salida: str | Path, semilla: int = 7, n_restaurantes: int = 48,
            inicio: str = "2024-11-04", fin: str = "2026-11-01", calentamiento: int = 110,
            tasa_puntuales: float = 10.0, tasa_cambios: float = 1.5, choques_mercado: int = 5) -> dict:
    """Genera el dataset sintético y lo escribe en `dir_salida`. Devuelve los DataFrames."""
    rng = np.random.default_rng(semilla)
    fechas = pd.date_range(inicio, fin, freq="D")
    T = len(fechas)
    rest = _restaurantes(n_restaurantes, fechas, rng)
    marcas_por_pais = rest.groupby("pais")["marca"].unique().to_dict()
    cal = _calendario(fechas, marcas_por_pais, rng)

    # Factor de mercado diario por país (AR(1)) + choques sistémicos etiquetados
    mercado, etiquetas = {}, []
    ev_id = 0
    for pais in marcas_por_pais:
        e = rng.normal(0, 0.022, T)
        m = np.zeros(T)
        for t in range(1, T):
            m[t] = 0.55 * m[t - 1] + e[t]
        for t in rng.choice(np.arange(calentamiento, T - 5), size=choques_mercado, replace=False):
            mag = -rng.uniform(0.16, 0.28)
            m[t] += mag
            ev_id += 1
            etiquetas.append({"evento_id": f"E{ev_id:04d}", "restaurante_id": "*", "pais": pais,
                              "canal": "TODOS", "tipo": "mercado", "direccion": "caída",
                              "fecha_inicio": fechas[t], "fecha_fin": fechas[t],
                              "magnitud_pct": round(100 * (np.exp(mag) - 1), 1), "palanca": "tickets"})
        mercado[pais] = m

    dia_anio = fechas.dayofyear.values
    dow = fechas.dayofweek.values
    filas_ventas = []

    for _, r in rest.iterrows():
        rid, marca, pais, tip = r.restaurante_id, r.marca, r.pais, r.tipologia
        c = cal[(cal.pais == pais) & (cal.marca == marca)].set_index("fecha").loc[fechas]
        canales = list(MIX[tip].keys())
        base_total = rng.lognormal(np.log(620), 0.30)          # tickets/día del restaurante
        fase = rng.uniform(-0.4, 0.4)
        amp = rng.uniform(0.04, 0.10)
        estacional = amp * np.sin(2 * np.pi * (dia_anio - 110) / 365.25 + fase)
        tendencia = rng.normal(0.0, 0.05) * np.arange(T) / 365.0
        ef_camp = rng.normal(0.08, 0.025)
        abierto = np.ones(T, dtype=bool)
        rampa = np.zeros(T)
        if pd.notna(r.fecha_apertura):
            t0 = int(np.searchsorted(fechas, r.fecha_apertura))
            abierto[:t0] = False
            rampa[t0:] = 0.25 * np.exp(-np.arange(T - t0) / 25.0)   # efecto novedad
        if pd.notna(r.fecha_cierre):
            abierto[int(np.searchsorted(fechas, r.fecha_cierre)) + 1:] = False

        # --- Eventos inyectados (efecto en log sobre tickets o ticket medio) ---
        inj_tk = {cn: np.zeros(T) for cn in canales}
        inj_tm = {cn: np.zeros(T) for cn in canales}
        t_validos = np.where(abierto)[0]
        t_validos = t_validos[(t_validos >= max(calentamiento, t_validos.min() + calentamiento)) & (t_validos < T - 2)]

        def registrar(tipo, canal, t0, t1, mag_log, palanca):
            nonlocal ev_id
            ev_id += 1
            etiquetas.append({"evento_id": f"E{ev_id:04d}", "restaurante_id": rid, "pais": pais,
                              "canal": canal, "tipo": tipo,
                              "direccion": "caída" if mag_log < 0 else "subida",
                              "fecha_inicio": fechas[t0], "fecha_fin": fechas[min(t1, T - 1)],
                              "magnitud_pct": round(100 * (np.exp(mag_log) - 1), 1), "palanca": palanca})

        # Cambios persistentes (nivel o tendencia), separados entre sí
        ocupados = []
        if len(t_validos) > 150:
            for _ in range(rng.poisson(tasa_cambios)):
                t0 = int(rng.choice(t_validos[t_validos < T - 21]))
                if any(abs(t0 - o) < 110 for o in ocupados):
                    continue
                ocupados.append(t0)
                signo = -1 if rng.random() < 0.7 else 1
                canal = "TODOS" if rng.random() < 0.5 else str(rng.choice(canales))
                afect = canales if canal == "TODOS" else [canal]
                palanca = "tickets" if rng.random() < 0.8 else "ticket_medio"
                destino = inj_tk if palanca == "tickets" else inj_tm
                if rng.random() < 0.65:                                     # cambio de nivel
                    mag = signo * rng.uniform(0.10, 0.28)
                    if palanca == "ticket_medio":
                        mag *= 0.7
                    t1 = T - 1 if rng.random() < 0.6 else min(T - 1, t0 + int(rng.integers(42, 70)))
                    for cn in afect:
                        destino[cn][t0:t1 + 1] += mag
                    registrar("cambio_nivel", canal, t0, t1, mag, palanca)
                else:                                                        # cambio de tendencia
                    mag = signo * rng.uniform(0.15, 0.32)
                    dur = int(rng.integers(40, 70))
                    perfil = np.clip(np.arange(T - t0) / dur, 0, 1) * mag
                    for cn in afect:
                        destino[cn][t0:] += perfil
                    registrar("cambio_tendencia", canal, t0, t0 + dur, mag, palanca)

        # Anomalías puntuales (1-3 días)
        usados = set()
        for _ in range(rng.poisson(tasa_puntuales) if len(t_validos) > 150 else 0):
            t0 = int(rng.choice(t_validos))
            if any(abs(t0 - u) < 4 for u in usados):
                continue
            usados.add(t0)
            dur = int(rng.choice([1, 1, 1, 2, 3]))
            signo = -1 if rng.random() < 0.65 else 1
            canal = "TODOS" if rng.random() < 0.4 else str(rng.choice(canales))
            afect = canales if canal == "TODOS" else [canal]
            palanca = "tickets" if rng.random() < 0.8 else "ticket_medio"
            if signo < 0:
                mag = np.log(1 - rng.uniform(0.25, 0.70))
            else:
                mag = np.log(1 + rng.uniform(0.25, 0.80))
            if palanca == "ticket_medio":
                mag *= 0.6
            destino = inj_tk if palanca == "tickets" else inj_tm
            for cn in afect:
                destino[cn][t0:t0 + dur] += mag
            registrar("puntual", canal, t0, t0 + dur - 1, mag, palanca)

        # --- Series por canal ---
        for cn in canales:
            sigma = rng.uniform(0.05, 0.09)
            ruido = rng.normal(0, sigma, T) + 0.5 * sigma * rng.standard_t(4, T) * (rng.random(T) < 0.05)
            log_mu = (np.log(base_total * MIX[tip][cn]) + np.log(np.array(DOW[cn])[dow]) + estacional
                      + tendencia + rampa
                      + EF_FESTIVO[cn] * c.festivo.values + EF_NO_LECTIVO[cn] * c.no_lectivo.values
                      + EF_EVENTO[cn] * c.evento.values + ef_camp * c.campania.values
                      + CARGA_MERCADO[cn] * mercado[pais] + inj_tk[cn] + ruido)
            if cn == "Delivery":
                log_mu += 0.10 * np.arange(T) / 365.0                       # delivery crece en toda la red
            tickets = rng.poisson(np.exp(log_mu))
            tm = (TICKET_MEDIO[marca] * TM_CANAL[cn] * (1 + 0.035 * np.arange(T) / 365.0)
                  * np.exp(rng.normal(0, 0.02, T) + inj_tm[cn] - 0.03 * c.campania.values))
            ventas = np.round(tickets * tm, 2)
            df = pd.DataFrame({"restaurante_id": rid, "fecha": fechas, "canal": cn,
                               "ventas": ventas, "tickets": tickets})[abierto]
            filas_ventas.append(df)

    ventas = pd.concat(filas_ventas, ignore_index=True)
    ventas["ticket_medio"] = np.round(ventas.ventas / ventas.tickets.clip(lower=1), 2)
    cols_etiq = ["evento_id", "restaurante_id", "pais", "canal", "tipo", "direccion", "fecha_inicio", "fecha_fin",
                 "magnitud_pct", "palanca"]
    etiq = (pd.DataFrame(etiquetas, columns=cols_etiq).sort_values(["fecha_inicio", "restaurante_id"])
            .reset_index(drop=True))

    out = Path(dir_salida)
    out.mkdir(parents=True, exist_ok=True)
    ventas.to_csv(out / "ventas.csv", index=False)
    cal.to_csv(out / "calendario.csv", index=False)
    rest.to_csv(out / "restaurantes.csv", index=False)
    etiq.to_csv(out / "etiquetas.csv", index=False)
    return {"ventas": ventas, "calendario": cal, "restaurantes": rest, "etiquetas": etiq}


def muestra_tickets(ventas: pd.DataFrame, n_restaurantes: int = 2, dias: int = 14, semilla: int = 1) -> pd.DataFrame:
    """Desagrega una pequeña parte del agregado a nivel de ticket (para probar el agregador)."""
    rng = np.random.default_rng(semilla)
    ids = sorted(ventas.restaurante_id.unique())[:n_restaurantes]
    fechas = sorted(ventas.fecha.unique())[-dias:]
    sub = ventas[ventas.restaurante_id.isin(ids) & ventas.fecha.isin(fechas)]
    filas = []
    for row in sub.itertuples(index=False):
        n = int(row.tickets)
        if n == 0:
            continue
        pesos = rng.dirichlet(np.full(n, 8.0))
        horas = np.clip(rng.normal(15.5, 4.0, n), 8, 23.9)
        filas.append(pd.DataFrame({
            "restaurante_id": row.restaurante_id,
            "fecha_hora": pd.Timestamp(row.fecha) + pd.to_timedelta(horas, unit="h"),
            "canal": row.canal, "importe": np.round(row.ventas * pesos, 2)}))
    tk = pd.concat(filas, ignore_index=True)
    tk.insert(0, "ticket_id", np.arange(1, len(tk) + 1))
    return tk
