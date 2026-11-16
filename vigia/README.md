# Vigía · radar de anomalías y cambios de tendencia en ventas

Prototipo para el reto **Restaurant Brands Europe** de **IndesIAhack 2026**: detecta, prioriza y explica anomalías y
cambios de tendencia en ventas de restaurantes, y se lo cuenta a negocio en su idioma.

> «Queremos saber antes qué restaurante, canal o periodo se está desviando, cuánto importa y por qué merece revisión.»

| El reto pide | Vigía entrega | Dónde |
|---|---|---|
| Detectar anomalías puntuales y cambios de tendencia | Días atípicos, cambios de nivel, cambios de tendencia, movimientos de mercado | `src/vigia/baseline.py`, `detect.py` |
| Distinguir cambio persistente de ruido, estacionalidad o campañas | Patrón esperado en 3 capas: lo habitual del local, calendario, restaurantes comparables | `baseline.py` |
| Priorizar por impacto, severidad y persistencia | Puntuación 0-100 y prioridad Alta / Media / Baja | `prioritize.py` |
| Explicar sin «caja negra» | Texto de negocio, palanca (tickets o ticket medio), contexto y qué revisar | `explain.py` |
| Front con IA generativa | App Streamlit con copilot y control de cifras; panel HTML sin servidor | `app/`, `genai.py`, `report.py` |
| F1, precision@K, recall@K | Evaluación por evento y por celda, calibración con validación temporal | `evaluate.py`, `calibrar.py` |
| Código claro, pipeline ejecutable | Un comando, configuración en YAML, 13 tests | `cli.py`, `config/`, `tests/` |

## Puesta en marcha (3 minutos)

```bash
python -m venv .venv && source .venv/bin/activate        # Python 3.10 o superior
pip install -e ".[app,dev]"

vigia generar      # datos sintéticos con anomalías etiquetadas -> data/sintetico/
vigia ejecutar     # detecta, prioriza, explica y evalúa        -> outputs/
vigia app          # aplicación para negocio (Streamlit)
pytest -q          # 13 tests
```

Salidas en `outputs/`:

- `alertas.csv` y `alertas_principales.csv`: la tabla de alertas (restaurante, fechas, canal, métrica, tipo, puntuación, impacto estimado, explicación, recomendación).
- `panel_alertas.html`: panel autocontenido, se abre con doble clic.
- `metricas.json` y `metricas.txt`: F1, precisión, cobertura, top-K y días hasta el aviso.
- `evaluacion_eventos.csv`: qué anomalía etiquetada se detectó y cuál no.

## Con los datos reales de RBE

1. Copia `ventas.csv`, `calendario.csv` y `restaurantes.csv` (CSV o Parquet) en una carpeta, por ejemplo `data/rbe/`. Si hay anomalías etiquetadas, `etiquetas.csv`.
2. Crea `config/rbe.yaml` solo con lo que cambia: la carpeta y los nombres de columna.

```yaml
datos:
  dir: data/rbe
  nivel_ticket: true            # si llega una fila por ticket (necesita fecha_hora e importe)
  columnas:
    ventas: {restaurante_id: store_id, fecha: business_date, canal: channel, ventas: net_sales, tickets: transactions}
```

3. `vigia -c config/rbe.yaml ejecutar`, y con etiquetas `vigia -c config/rbe.yaml calibrar`.

La guía completa, con las preguntas que hay que hacer al mentor el primer día, está en [`docs/DATOS_REALES.md`](docs/DATOS_REALES.md).

## IA generativa (opcional)

Sin configurar nada, las explicaciones salen de plantillas deterministas. Para activar el copilot generativo:

```bash
pip install -e ".[genai]"
export VIGIA_LLM_PROVIDER=anthropic      # o openai (también Azure OpenAI o cualquier API compatible con OPENAI_BASE_URL)
export VIGIA_LLM_MODEL=<modelo>
export ANTHROPIC_API_KEY=...             # u OPENAI_API_KEY
vigia preguntar "¿Qué tengo que mirar primero esta semana?"
```

La IA redacta, no calcula: recibe fichas de hechos ya verificados y cada respuesta pasa un control que descarta
cualquier cifra que no esté en esas fichas. Si falla la red o el control, se muestra la explicación de plantilla.

## Resultados sobre los datos sintéticos

Medidos con `vigia ejecutar` sobre el dataset por defecto (48 restaurantes, 2 años, 535 anomalías inyectadas):

| | Precisión | Cobertura | F1 |
|---|---|---|---|
| Global, por evento | 0,85 | 0,68 | **0,76** |
| Días atípicos | 0,88 | 0,66 | 0,75 |
| Cambios de nivel y tendencia | 0,70 | 0,90 | 0,79 |
| Mercado | 0,79 | 0,73 | 0,76 |

- Las 25 alertas de mayor prioridad son todas anomalías reales; de las 100 primeras, 94.
- Un cambio de nivel se avisa a los 8 días (mediana); uno de tendencia, a los 29.
- En datos sin ninguna anomalía sale en torno a 1 alerta por restaurante y año, casi todas de prioridad baja.
- Con otras semillas del generador el F1 global queda entre 0,70 y 0,76.

**Estas cifras miden el método sobre datos que hemos fabricado nosotros. No predicen el resultado con los datos de RBE.**
El detalle y las limitaciones están en [`docs/INFORME_TECNICO.md`](docs/INFORME_TECNICO.md).

## Estructura

```
config/default.yaml        todos los umbrales, comentados
src/vigia/
  synth.py                 generador de datos sintéticos con etiquetas
  io.py                    carga, mapeo de columnas, agregación de tickets, panel fechas × series
  baseline.py              patrón esperado y rareza (referencias rápida y lenta, calendario, comparables)
  detect.py                episodios: día atípico, cambio de nivel/tendencia, vuelta, mercado; Isolation Forest
  prioritize.py            impacto en €, palanca, contexto, agrupación, prioridad y confianza
  explain.py               explicación y recomendación en lenguaje de negocio; ficha de hechos
  genai.py                 copilot con control de cifras
  evaluate.py, calibrar.py F1, top-K, anticipación; calibración con validación temporal
  report.py                panel HTML autocontenido
  pipeline.py, cli.py      orquestación y línea de comandos
app/streamlit_app.py       aplicación para negocio
docs/                      arquitectura, informe técnico, diccionario de negocio, guía de datos reales
tests/                     13 tests (calidad mínima, falsas alarmas, fuga de futuro, control de cifras)
```
