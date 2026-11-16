"""Vigía · aplicación para negocio: ranking de alertas, detalle con gráfico y copilot.

    streamlit run app/streamlit_app.py        (o: vigia app)

Sin clave de IA funciona igual, con explicaciones de plantilla. Para activar la IA generativa:
    export VIGIA_LLM_PROVIDER=anthropic|openai   VIGIA_LLM_MODEL=<modelo>   (+ la clave del proveedor)
"""
from __future__ import annotations

import os
import warnings

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from vigia import genai, pipeline
from vigia.config import cargar_config
from vigia.explain import eur, fecha, pct

warnings.filterwarnings("ignore", category=RuntimeWarning)
st.set_page_config(page_title="Vigía · radar de ventas", layout="wide")

AZUL, GRIS, ROJO = "#2a78d6", "#6f6d66", "#d03b3b"
PAISES = {"ES": "España", "PT": "Portugal", "IT": "Italia"}


@st.cache_resource(show_spinner="Analizando ventas…")
def cargar(ruta_cfg: str | None):
    cfg = cargar_config(ruta_cfg)
    return pipeline.ejecutar(cfg, verbose=False), genai.crear_llm(cfg)


res, llm = cargar(os.environ.get("VIGIA_CONFIG"))
al = res.alertas[res.alertas.agrupada_en == ""].copy()
hoy = res.panel.fechas[-1]

st.title("Vigía · radar de ventas")
st.caption(f"{res.panel.series.restaurante_id.nunique()} restaurantes · datos hasta el {fecha(hoy)} · "
           f"explicaciones: {'IA generativa con control de cifras' if llm else 'plantilla (IA no configurada)'}")

# ------------------------------------------------------------------ filtros (una fila, encima de todo)
c = st.columns([1.2, 1, 1.4, 1.1, 1, 1, 1])
periodo = c[0].selectbox("Periodo", ["Últimos 30 días", "Últimos 90 días", "Todo el histórico"], index=1)
prioridad = c[1].multiselect("Prioridad", ["Alta", "Media", "Baja"])
tipo = c[2].multiselect("Tipo de alerta", sorted(al.tipo_negocio.unique()))
sentido = c[3].selectbox("Sentido", ["Caídas y subidas", "Solo caídas", "Solo subidas"])
marca = c[4].multiselect("Marca", sorted(al.marca.unique()))
pais = c[5].multiselect("País", sorted(al.pais.unique()), format_func=lambda p: PAISES.get(p, p))
canal = c[6].multiselect("Canal", sorted(al.canal.unique()))

f = al
if periodo != "Todo el histórico":
    f = f[f.fecha_fin >= hoy - pd.Timedelta(days=30 if "30" in periodo else 90)]
for col, vals in (("prioridad", prioridad), ("tipo_negocio", tipo), ("marca", marca), ("pais", pais), ("canal", canal)):
    if vals:
        f = f[f[col].isin(vals)]
if sentido != "Caídas y subidas":
    f = f[f.direccion == ("caída" if "caídas" in sentido else "subida")]
f = f.sort_values("score", ascending=False)

k = st.columns(4)
k[0].metric("Alertas que revisar", len(f))
k[1].metric("De prioridad alta", int((f.prioridad == "Alta").sum()))
k[2].metric("Ventas por debajo de lo habitual", eur(f[f.direccion == "caída"].impacto_eur.sum()))
k[3].metric("Siguen abiertas hoy", int((f.estado == "abierta").sum()))

tab_alertas, tab_copilot, tab_calidad = st.tabs(["Alertas", "Copilot", "Calidad y método"])

# ------------------------------------------------------------------ alertas
with tab_alertas:
    izq, der = st.columns([1.05, 1.4])
    with izq:
        st.subheader("Ranking")
        vista = f[["alerta_id", "prioridad", "score", "titulo", "impacto_eur", "dias", "estado", "confianza"]].rename(columns={
            "alerta_id": "Id", "prioridad": "Prioridad", "score": "Puntos", "titulo": "Alerta", "impacto_eur": "Impacto (€)",
            "dias": "Días", "estado": "Estado", "confianza": "Confianza"})
        sel = st.dataframe(vista, hide_index=True, height=620, on_select="rerun", selection_mode="single-row",
                           column_config={"Impacto (€)": st.column_config.NumberColumn(format="%.0f"),
                                          "Puntos": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
        filas = sel.selection.rows if sel and sel.selection else []
        st.download_button("Descargar tabla de alertas (CSV)", res.tabla(True).to_csv(index=False).encode("utf-8"),
                           "alertas_vigia.csv", "text/csv")
    with der:
        if f.empty:
            st.info("Ninguna alerta con estos filtros. Amplía el periodo o quita algún filtro.")
        else:
            a = f.iloc[filas[0] if filas else 0].to_dict()
            st.subheader(a["titulo"])
            st.caption(f"{a['alerta_id']} · prioridad {a['prioridad'].lower()} ({a['score']:.0f}/100) · {a['tipo_negocio']} · "
                       f"{a['marca']} · {PAISES.get(a['pais'], a['pais'])} · {a['canal']} · {a['estado']} · confianza {a['confianza'].lower()}")
            texto = genai.redactar_alerta(a, llm)
            st.write(texto["texto"].split("\n\nQué revisar:")[0] if texto["origen"] == "plantilla" else texto["texto"])
            if texto["origen"] == "plantilla":
                st.info(f"**Qué revisar.** {a['recomendacion']}")
            if texto.get("aviso"):
                st.caption(texto["aviso"])
            m = st.columns(4)
            m[0].metric("Vendido en el periodo", eur(a["real_eur"]), f"habitual {eur(a['esperado_eur'])}", delta_color="off")
            m[1].metric("Diferencia", eur(a["impacto_eur"]), pct(a["desviacion_pct"]))
            m[2].metric("Tickets", pct(a["tickets_pct"]), f"ticket medio {pct(a['ticket_medio_pct'])}", delta_color="off")
            proy = a.get("impacto_proyectado_4s_eur")
            m[3].metric("Si sigue igual (4 semanas)", eur(proy) if pd.notna(proy) else "n/a")

            s = pipeline.serie_alerta(res, a, margen=63)
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=s.fecha, y=s.banda_sup, line=dict(width=0), hoverinfo="skip", showlegend=False))
            fig.add_trace(go.Scatter(x=s.fecha, y=s.banda_inf, line=dict(width=0), fill="tonexty", fillcolor="rgba(111,109,102,.16)",
                                     name="Margen normal", hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=s.fecha, y=s.esperado, name="Lo habitual", line=dict(color=GRIS, width=1.5, dash="dash"),
                                     hovertemplate="%{y:,.0f} €"))
            fig.add_trace(go.Scatter(x=s.fecha, y=s.real, name="Ventas reales", line=dict(color=AZUL, width=2),
                                     hovertemplate="%{y:,.0f} €"))
            fig.add_vrect(x0=a["fecha_inicio"] - pd.Timedelta(hours=12), x1=a["fecha_fin"] + pd.Timedelta(hours=12),
                          fillcolor=ROJO, opacity=0.12, line_width=0, annotation_text="Periodo en alerta",
                          annotation_position="top left")
            fig.update_layout(height=340, margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified",
                              legend=dict(orientation="h", y=-0.15), yaxis_title="Ventas diarias (€)", separators=",.")
            st.plotly_chart(fig, width="stretch")
            with st.expander("Por qué tiene esta prioridad"):
                p = st.columns(3)
                p[0].progress(float(a["comp_impacto"]), text=f"Euros en juego · {a['comp_impacto'] * 100:.0f}/100")
                p[1].progress(float(a["severidad"]), text=f"Se sale de lo normal · {a['severidad'] * 100:.0f}/100")
                p[2].progress(float(a["persistencia"]), text=f"Duración · {a['persistencia'] * 100:.0f}/100")
                st.caption(f"Confianza {a['confianza'].lower()}: {a['confianza_motivo'] or 'señal moderada'}. "
                           f"Alertas previas en esta serie en 12 meses: {a['alertas_previas_12m']}.")

# ------------------------------------------------------------------ copilot
with tab_copilot:
    st.caption("Pregunta en lenguaje natural. El copilot solo usa la tabla de alertas: no calcula ni inventa cifras, "
               "y cada respuesta pasa un control que descarta cualquier número que no esté en los datos.")
    ejemplos = ["¿Qué tengo que mirar primero esta semana?", "¿Qué pasa con Delivery en España?",
                "¿Hay algún restaurante perdiendo ventas de forma gradual?", "Resume las alertas abiertas de Burger King"]
    cols = st.columns(len(ejemplos))
    for col, e in zip(cols, ejemplos):
        if col.button(e, width="stretch"):
            st.session_state["pregunta"] = e
    st.session_state.setdefault("chat", [])
    for rol, txt in st.session_state["chat"]:
        st.chat_message(rol).write(txt)
    q = st.chat_input("Escribe tu pregunta") or st.session_state.pop("pregunta", None)
    if q:
        st.chat_message("user").write(q)
        r = genai.responder(q, res.alertas, llm, int(res.cfg.genai.max_alertas_contexto))
        txt = r["texto"] + (f"\n\n_{r['aviso']}_" if r.get("aviso") else "")
        st.chat_message("assistant").write(txt)
        st.session_state["chat"] += [("user", q), ("assistant", txt)]

# ------------------------------------------------------------------ calidad
with tab_calidad:
    if res.metricas:
        g = res.metricas["global"]
        st.subheader("Calidad de la detección (contra anomalías etiquetadas)")
        q = st.columns(3)
        q[0].metric("F1", f"{g['f1']:.2f}".replace(".", ","))
        q[1].metric("Precisión", f"{g['precision']:.0%}", help="De cada 100 alertas, cuántas eran anomalías reales")
        q[2].metric("Cobertura", f"{g['recall']:.0%}", help="De cada 100 anomalías reales, cuántas se avisaron")
        st.dataframe(pd.DataFrame(res.metricas["por_familia"]).T.rename(columns={"precision": "Precisión", "recall": "Cobertura", "f1": "F1"}))
        st.dataframe(pd.DataFrame(res.metricas["top_k"]).T.rename(columns={"precision_at_k": "Precisión en las primeras K", "recall_at_k": "Cobertura con las primeras K"}))
        if "sintetico" in str(res.cfg.datos.dir):
            st.warning("Estas cifras se miden sobre datos sintéticos generados por el propio proyecto. No predicen el resultado con datos reales de RBE.")
    else:
        st.info("Este conjunto de datos no trae etiquetas: la calidad se valida con negocio revisando las primeras alertas del ranking.")
    st.subheader("Efecto habitual del calendario sobre las ventas, por canal")
    ef = (pd.DataFrame(res.aj_v.betas).T.astype(float).apply(lambda x: (x.map(lambda v: f"{(2.718281828 ** v - 1) * 100:+.1f} %")))
          .rename(columns={"festivo": "Festivo", "no_lectivo": "No lectivo", "evento": "Evento", "campania": "Campaña"}))
    st.dataframe(ef)
