<p align="center">
  <img src="docs/media/cabecera.svg" width="100%" alt="Vigía: detecta, prioriza y explica las anomalías y los cambios de tendencia en las ventas de unos 1.300 restaurantes">
</p>

<p align="center">
  <a href="#puesta-en-marcha-3-minutos"><b>Puesta en marcha</b></a> ·
  <a href="#cómo-funciona"><b>Cómo funciona</b></a> ·
  <a href="#la-aplicación"><b>La aplicación</b></a> ·
  <a href="#resultados-sobre-los-datos-sintéticos"><b>Resultados</b></a> ·
  <a href="docs/INFORME_TECNICO.md"><b>Informe técnico</b></a>
</p>

# Vigía · radar de anomalías y cambios de tendencia en ventas

Prototipo para el reto **Restaurant Brands Europe** de **IndesIAhack 2026**: detecta, prioriza y explica anomalías y
cambios de tendencia en ventas de restaurantes, y se lo cuenta a negocio en su idioma.

> «Queremos saber antes qué restaurante, canal o periodo se está desviando, cuánto importa y por qué merece revisión.»

<p align="center"><img src="docs/media/portada.gif" width="100%" alt="Portada de Vigía: el mapa de la red con las regiones que tienen alertas abiertas latiendo; al pulsar una región, el mapa se acerca a sus locales"></p>

| El reto pide | Vigía entrega | Dónde |
|---|---|---|
| Detectar anomalías puntuales y cambios de tendencia | Días atípicos, cambios de nivel, cambios de tendencia, movimientos de mercado | `src/vigia/baseline.py`, `detect.py` |
| Distinguir cambio persistente de ruido, estacionalidad o campañas | Patrón esperado en 3 capas: lo habitual del local, calendario, restaurantes comparables | `baseline.py` |
| Priorizar por impacto, severidad y persistencia | Puntuación 0-100 y prioridad Alta / Media / Baja | `prioritize.py` |
| Explicar sin «caja negra» | Texto de negocio, palanca (tickets o ticket medio), contexto y qué revisar | `explain.py` |
| Front con IA generativa | Aplicación web con copilot y control de cifras; funciona también como un único fichero HTML | `web.py`, `web/`, `genai.py` |
| F1, precision@K, recall@K | Evaluación por evento y por celda, calibración con validación temporal | `evaluate.py`, `calibrar.py` |
| Código claro, pipeline ejecutable | Un comando, configuración en YAML, 22 tests | `cli.py`, `config/`, `tests/` |

## Cómo funciona

<p align="center"><img src="docs/media/pipeline.svg" width="100%" alt="Seis pasos: datos, lo habitual, detección, prioridad, explicación con IA y la app"></p>

Un solo comando (`vigia ejecutar`) recorre los seis pasos: carga las ventas, calcula **lo habitual** de cada
restaurante y canal, busca lo que se aparta, le pone una **prioridad de 0 a 100**, redacta la explicación y genera la
aplicación en un único fichero HTML.

### Qué detecta

<p align="center"><img src="docs/media/deteccion.svg" width="100%" alt="Cuatro tipos de aviso frente a lo habitual: día atípico, cambio de nivel, cambio de tendencia y movimiento de mercado"></p>

Lo habitual se construye en tres capas: el propio historial del local, el calendario (festivos y campañas) y los
restaurantes comparables. Así un festivo o una campaña no se confunden con una caída, y si se mueve todo un país a la
vez sale un solo aviso de mercado en lugar de uno por local.

### Cómo se prioriza

<p align="center"><img src="docs/media/prioridad.svg" width="100%" alt="Prioridad = 100 × impacto elevado a 0,5 × severidad elevado a 0,3 × persistencia elevado a 0,2 × ajustes; ejemplo con resultado 80, prioridad alta"></p>

Es una media geométrica ponderada: una alerta necesita algo de las tres cosas para subir arriba. Los pesos y los
umbrales están en `config/default.yaml` y en la aplicación se pueden mover en vivo desde cualquier alerta.

## Puesta en marcha (3 minutos)

```bash
python -m venv .venv && source .venv/bin/activate        # Python 3.10 o superior
pip install -e ".[app,dev]"

vigia generar      # datos sintéticos con anomalías etiquetadas -> data/sintetico/
vigia ejecutar     # detecta, prioriza, explica y evalúa        -> outputs/
vigia servir       # aplicación web en http://localhost:8000
pytest -q          # 22 tests (7 de navegador, se omiten sin Playwright)
```

Salidas en `outputs/`:

- `alertas.csv` y `alertas_principales.csv`: la tabla de alertas (restaurante, fechas, canal, métrica, tipo, puntuación, impacto estimado, explicación, recomendación).
- `vigia_app.html`: la aplicación completa en un solo fichero. Se abre con doble clic, sin servidor ni internet.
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

## La aplicación

Pensada para la primera hora de la mañana de alguien de Operaciones o BI. Ventanas de cristal sobre un paisaje al
atardecer, un riel de secciones a la izquierda y una barra flotante abajo para buscar y filtrar desde cualquier vista.

| | |
|---|---|
| <img src="docs/media/briefing.gif" alt="Briefing de hoy: las alertas abiertas como una baraja de cartas que se van pasando"> | <img src="docs/media/detalle.gif" alt="Detalle de una alerta: índice numerado a la izquierda y cada apartado en su tarjeta"> |
| **Briefing de hoy.** Las alertas abiertas, de más a menos prioritaria, como una baraja: cada carta trae la frase clave, el gráfico frente a lo habitual y el plan de la IA para aceptarlo. | **Detalle de una alerta.** Índice numerado y cada apartado en su tarjeta: resumen, ventas, qué hacer, por qué no es ruido, prioridad, impacto, pregunta a la IA y fuentes. |
| <img src="docs/media/red.gif" alt="La red en modo oscuro: el mapa rebobina día a día y muestra qué alertas estaban abiertas cada día"> | <img src="docs/media/captura-hoy-oscuro.jpg" alt="Portada en modo oscuro"> |
| **La red.** El mapa rebobina día a día para ver cuándo habría avisado Vigía; al lado, cada marca frente a lo habitual y la tabla semana a semana por país, región y local. | **Claro y oscuro.** Toda la aplicación tiene los dos modos. |

Las vistas:

- **Hoy**: el mapa de la red con las alertas abiertas latiendo, las cifras del día, el briefing, la red semana a semana,
  el simulador «¿y si no hacemos nada?», la bandeja de tareas y el pulso por país.
- **Alertas**: todas las alertas, abiertas y cerradas, con su prioridad en un anillo. Se filtran por estado, marca,
  país, canal, dirección y tipo, o escribiendo como se habla: «BK de Madrid que caen», «drive abiertas».
- **La red**: mapa con rebobinar, cada marca frente a lo habitual y la matriz por niveles (país → región → local).
- **Tareas**: los pasos de los planes aceptados, de «Pendiente» a «Hecho».
- **Ajustes y ayuda**: tema, sonido, pesos de la prioridad y una guía rápida.

Más un asistente (el círculo de abajo a la derecha, o la tecla `/`). `vigia ejecutar` genera el fichero único;
`vigia servir` sirve la misma página y además activa el asistente con IA y guarda las valoraciones en
`outputs/feedback.csv`. Las decisiones de diseño están en [`docs/FRONT.md`](docs/FRONT.md).

## IA generativa (opcional)

Sin configurar nada, las explicaciones salen de plantillas deterministas. Para activar el copilot generativo:

```bash
pip install -e ".[genai]"
export VIGIA_LLM_PROVIDER=anthropic      # o openai (también Azure OpenAI o cualquier API compatible con OPENAI_BASE_URL)
export VIGIA_LLM_MODEL=<modelo>
export ANTHROPIC_API_KEY=...             # u OPENAI_API_KEY
vigia servir                             # copilot con IA en la aplicación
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
  web.py, web/             aplicación web: datos, HTML/CSS/JS, tipografía y mapa incrustados, servidor
  geo.py                   coordenadas aproximadas de provincias para situar restaurantes en el mapa
  pipeline.py, cli.py      orquestación y línea de comandos
app/streamlit_app.py       versión alternativa en Streamlit (`vigia app`)
docs/                      arquitectura, informe técnico, front, diccionario de negocio, guía de datos reales
tests/                     22 tests (calidad mínima, falsas alarmas, fuga de futuro, control de cifras, servidor, navegador)
scripts/medios_readme.py   ilustraciones animadas del README (SVG)           -> docs/media/
scripts/gifs_readme.py     GIF de la aplicación grabados con Playwright        -> docs/media/
scripts/capturas.py        capturas fijas de la aplicación con Playwright      -> docs/media/
```
