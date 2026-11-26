<p align="center">
  <img src="docs/media/cabecera.svg" width="100%" alt="Vigía: detecta, prioriza y explica las anomalías y los cambios de tendencia en las ventas de unos 1.300 restaurantes">
</p>

<p align="center">
  <a href="#puesta-en-marcha-3-minutos"><b>Puesta en marcha</b></a> ·
  <a href="#cómo-funciona"><b>Cómo funciona</b></a> ·
  <a href="#la-aplicación"><b>La aplicación</b></a> ·
  <a href="#cuatro-idiomas"><b>Idiomas</b></a> ·
  <a href="#resultados-sobre-los-datos-sintéticos"><b>Resultados</b></a> ·
  <a href="docs/INFORME_TECNICO.md"><b>Informe técnico</b></a>
</p>

# Vigía · radar de anomalías y cambios de tendencia en ventas

Prototipo para el reto **Restaurant Brands Europe** de **IndesIAhack 2026**: detecta, prioriza y explica anomalías y
cambios de tendencia en ventas de restaurantes, y se lo cuenta a negocio en su idioma: español, portugués, italiano o inglés.

> «Queremos saber antes qué restaurante, canal o periodo se está desviando, cuánto importa y por qué merece revisión.»

<p align="center"><img src="docs/media/portada.gif" width="100%" alt="Portada de Vigía: el mapa de la red con las regiones que tienen alertas abiertas latiendo; al pulsar una región, el mapa se acerca a sus locales"></p>

| El reto pide | Vigía entrega | Dónde |
|---|---|---|
| Detectar anomalías puntuales y cambios de tendencia | Días atípicos, cambios de nivel, cambios de tendencia, movimientos de mercado | `src/vigia/baseline.py`, `detect.py` |
| Distinguir cambio persistente de ruido, estacionalidad o campañas | Patrón esperado en 3 capas: lo habitual del local, calendario, restaurantes comparables | `baseline.py` |
| Priorizar por impacto, severidad y persistencia | Puntuación 0-100 y prioridad Alta / Media / Baja | `prioritize.py` |
| Explicar sin «caja negra» | Texto de negocio, palanca (tickets o ticket medio), contexto y qué revisar, en 4 idiomas | `explain.py` |
| Front con IA generativa | Aplicación web con asistente, plan de acción que se rehace con texto libre y control de cifras; funciona también como un único fichero HTML | `web.py`, `web/`, `genai.py` |
| F1, precision@K, recall@K | Evaluación por evento y por celda, calibración con validación temporal | `evaluate.py`, `calibrar.py` |
| Código claro, pipeline ejecutable | Un comando, configuración en YAML, 34 tests | `cli.py`, `config/`, `tests/` |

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
pytest -q          # 34 tests (13 de navegador, se omiten sin Playwright)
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

### En Databricks

[`notebooks/vigia_databricks.py`](notebooks/vigia_databricks.py) reproduce la entrega en la plataforma: instala el paquete desde el repositorio, lee los datos del volumen, genera `anomalias.csv` con `vigia detectar`, lo valida con el validador del reto y enseña las primeras alertas. Las rutas van en los widgets y no necesita claves. Imprime la huella sha256 del fichero para compararla con la ejecución local. La web no se monta en Databricks.

## La aplicación

Pensada para la primera hora de la mañana de alguien de Operaciones o BI. Estilo «Retrofuturo»: consolas crema con
pantallas de fósforo ámbar para el mapa y los gráficos, rótulos de cartel y la línea temporal en tres bandas naranjas
cruzando el fondo. Un riel de secciones a la izquierda (en el móvil, una barra de pestañas abajo) y modo claro y oscuro.

<p align="center"><img src="docs/media/logo.gif" width="400" alt="Al abrir la app, el logo de Vigía, un catalejo, gira hacia nosotros; nos acercamos al ocular y su aro se convierte en el visor, donde se dibuja la línea de ventas con el pico encontrado"></p>

Al abrirla, el logo cuenta lo que hace Vigía: el catalejo gira hacia nosotros, nos acercamos al ocular y su aro se
convierte en el visor, donde se dibuja la línea de ventas con el pico encontrado. Es un catalejo en 3D visto en
perspectiva, así que gira de verdad. Corre una vez por sesión y se salta con un clic o Esc.

| | |
|---|---|
| <img src="docs/media/briefing.gif" alt="Briefing de hoy: las alertas abiertas como una baraja de cartas que se van pasando"> | <img src="docs/media/detalle.gif" alt="Detalle de una alerta: índice numerado, cada apartado en su tarjeta y el plan de la IA rehecho con una indicación escrita"> |
| **Briefing de hoy.** Las alertas abiertas, de más a menos prioritaria, como una baraja: cada carta trae la frase clave, el gráfico frente a lo habitual y el plan de la IA para aceptarlo. | **Detalle de una alerta.** Índice numerado y cada apartado en su tarjeta. El plan se ajusta escribiendo lo que haga falta («el gerente está de vacaciones»); con la IA conectada, lo rehace entero. A la IA también se le pregunta con texto libre. |
| <img src="docs/media/red.gif" alt="La red en modo oscuro: el mapa rebobina día a día, a doble velocidad y paso a paso"> | <img src="docs/media/captura-alertas-ingles.jpg" alt="La lista de alertas en inglés"> |
| **La red.** El mapa rebobina para ver cuándo habría avisado Vigía: a ×1, ×2 o ×4, día a día o semana a semana, o saltando a una fecha del calendario. | **En cuatro idiomas.** Interfaz, alertas y asistente en español, portugués, italiano e inglés. |
| <img src="docs/media/captura-hoy-oscuro.jpg" alt="Portada en modo oscuro"> | <img src="docs/media/captura-hoy-movil.jpg" alt="Portada en el móvil" width="45%"> |
| **Claro y oscuro.** Toda la aplicación tiene los dos modos. | **En el móvil.** Una columna y barra de pestañas abajo; el detalle ocupa la pantalla. |

Las vistas:

- **Hoy**: el mapa de la red con las alertas abiertas latiendo, las cifras del día, el briefing, la red semana a semana,
  el simulador «¿y si no hacemos nada?», la bandeja de tareas y el pulso por país.
- **Alertas**: todas las alertas, abiertas y cerradas, con su prioridad en un anillo; las caídas en rojo y las subidas
  en verde. Se filtran por estado, marca, país, canal, dirección y tipo, o escribiéndole al asistente como se habla:
  «BK de Madrid que caen», «drive abiertas».
- **Detalle de una alerta**: resumen, ventas frente a lo habitual, qué hacer (el plan de la IA, que se acepta o se
  ajusta con una indicación escrita), por qué no es ruido, prioridad con pesos ajustables, impacto (lo perdido o lo vendido de
  más y cuánto suma si dura), pregunta a la IA y de dónde sale cada cifra.
- **La red**: mapa con rebobinar (velocidades, paso a paso y calendario), cada marca frente a lo habitual y la matriz
  por niveles (país → región → local).
- **Tareas**: los pasos de los planes aceptados, de «Pendiente» a «Hecho».
- **Ajustes y ayuda**: idioma, tema, sonido, pesos de la prioridad y una guía rápida.

Más un asistente (el robot con delantal de abajo a la derecha, o la tecla `/`). `vigia ejecutar` genera el fichero único;
`vigia servir` sirve la misma página y además activa el asistente con IA y guarda las valoraciones en
`outputs/feedback.csv`. Las decisiones de diseño están en [`docs/FRONT.md`](docs/FRONT.md).

## Cuatro idiomas

Español, portugués, italiano e inglés, para los tres países del reto y para quien venga de fuera:

- **La interfaz** se traduce al pintarse (`src/vigia/web/i18n.js`): un diccionario de textos y unos patrones para las
  frases con datos. Fechas, cifras y moneda siguen el formato de cada idioma.
- **Las alertas** (título, explicación y qué revisar) se redactan ya en los cuatro idiomas en `explain.py`, con el mismo
  contenido y las mismas cifras.
- **La IA** responde en el idioma de la interfaz y pasa el mismo control de cifras.
- El idioma se cambia en Ajustes y se recuerda.

## IA generativa (opcional)

Sin configurar nada, las explicaciones salen de plantillas deterministas. Para activar el copilot generativo:

```bash
pip install -e ".[genai]"
export VIGIA_LLM_PROVIDER=anthropic      # o openai (cualquier API compatible con OPENAI_BASE_URL)
export VIGIA_LLM_MODEL=<modelo>
export ANTHROPIC_API_KEY=...             # u OPENAI_API_KEY
vigia servir                             # copilot con IA en la aplicación
vigia preguntar "¿Qué tengo que mirar primero esta semana?"
```

Para usar **Claude de IndesIA**, guarda estos campos en `.env.local` en la raíz del proyecto.
Usa la URL completa de «Endpoint (Anthropic)» del PDF y la clave «LLM endpoints» de 1Password.

```dotenv
VIGIA_LLM_PROVIDER=claude-indesia
VIGIA_LLM_MODEL=claude-sonnet-5-5
ANTHROPIC_ENDPOINT=https://<recurso>.services.ai.azure.com/anthropic/v1/messages
AZURE_OPENAI_API_KEY=<clave LLM endpoints>
```

Reinicia `vigia servir` y pregunta por una alerta en el chat. El pie «Redactado por la IA»
identifica una respuesta que superó el control de cifras. Si el servicio falla, se muestra la respuesta estándar.
El servidor envía la pregunta y las fichas de las alertas seleccionadas al recurso configurado.

Para probar **Azure OpenAI de IndesIA** en el mismo equipo, conserva la clave compartida
`AZURE_OPENAI_API_KEY`, cambia el valor de `VIGIA_LLM_PROVIDER` en `.env.local` y completa estos campos.
Copia la URL completa de «Endpoint (OpenAI)» del PDF, incluida la versión de API.

```dotenv
VIGIA_LLM_PROVIDER=azure
AZURE_OPENAI_ENDPOINT=https://<recurso>.cognitiveservices.azure.com/openai/responses?api-version=2025-04-01-preview
AZURE_OPENAI_DEPLOYMENT=gpt-6.1-sol             # o gpt-6-luna
```

**Estado (26/11/2026).** Funcionan los dos proveedores con los datos reales: 10 explicaciones y 6 preguntas
desde la web, todas redactadas por la IA y sin cifras descartadas por el control.

- **Claude Sonnet 5.5** (`claude-indesia`) es el que usamos: unos 3 s por respuesta.
- **Azure OpenAI** responde igual de bien, pero tarda unos 6-9 s. Los despliegues del recurso se llaman
  `gpt-6.1-sol` y `gpt-6-luna`, no como en el PDF: con `gpt-6.2`, `sol` o `luna` el servicio devuelve 404
  (`DeploymentNotFound`).
- Los Claude 5.5 razonan antes de responder por defecto. Vigía lo apaga en Sonnet (`between_tools`) y en Haiku
  (`disabled`) y en Opus baja el esfuerzo (`genai.esfuerzo`). Con el tope antiguo de 700 tokens se quedaban
  pensando sin escribir y casi todo caía a la plantilla; ahora el tope es `genai.max_tokens` (4000).

**Comprobación en la web.** Con las alertas generadas, ejecuta `vigia servir`, abre
`http://localhost:8000`, entra en el detalle de una alerta y pregunta «¿Qué conviene revisar?».
Comprueba que la respuesta lleva el pie «Redactado por la IA · cifras comprobadas por el motor».
El mensaje de arranque indica que hay un proveedor configurado. Ese pie confirma que respondió a la pregunta.
Para volver a Claude, cambia el selector a `claude-indesia` y reinicia el servidor.
Las variables ya definidas en la terminal tienen prioridad sobre `.env.local`, que Git ignora.

La IA redacta, no calcula: recibe fichas de hechos ya verificados y cada respuesta pasa un control que descarta
cualquier cifra que no esté en esas fichas. Si falla la red o el control, se muestra la explicación de plantilla.
Con `vigia servir` y la IA configurada, en la aplicación la IA explica cada alerta, responde al asistente y a las
preguntas sobre una alerta, y rehace el plan con la indicación que se le escriba, siempre en el idioma de la interfaz.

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
  explain.py               explicación y recomendación en lenguaje de negocio, en 4 idiomas; ficha de hechos
  genai.py                 copilot con control de cifras
  evaluate.py, calibrar.py F1, top-K, anticipación; calibración con validación temporal
  web.py, montaje.py, web/ aplicación web: datos, HTML/CSS/JS por vistas, idiomas (i18n.js), logo, tipografía y mapa incrustados, servidor
  geo.py                   coordenadas aproximadas de provincias para situar restaurantes en el mapa
  pipeline.py, cli.py      orquestación y línea de comandos
app/streamlit_app.py       versión alternativa en Streamlit (`vigia app`)
docs/                      arquitectura, informe técnico, front, diccionario de negocio, guía de datos reales
prototipos/logo/           prototipo del logo con su animación, fotograma a fotograma
tests/                     34 tests (montaje de la app, calidad mínima, falsas alarmas, fuga de futuro, control de cifras, servidor, navegador)
scripts/medios_readme.py   ilustraciones animadas del README (SVG)           -> docs/media/
scripts/gifs_readme.py     GIF de la aplicación grabados con Playwright        -> docs/media/
scripts/capturas.py        capturas fijas de la aplicación con Playwright      -> docs/media/
scripts/revisar_alertas.py contraste de las 100 primeras alertas (solo recuentos) -> docs/REVISION_ALERTAS.md
notebooks/vigia_databricks.py la entrega en Databricks: instala, detecta, valida y enseña las primeras alertas
```
