<p align="center">
  <img src="docs/media/cabecera.svg" width="100%" alt="Vigía: detecta, prioriza y explica las anomalías y los cambios de tendencia en las ventas de unos 1.300 restaurantes">
</p>

<p align="center">
  <a href="#reproducir-desde-cero"><b>Reproducir desde cero</b></a> ·
  <a href="#cómo-funciona"><b>Cómo funciona</b></a> ·
  <a href="#la-aplicación"><b>La aplicación</b></a> ·
  <a href="#resultados-verificados"><b>Resultados</b></a> ·
  <a href="#limitaciones"><b>Limitaciones</b></a> ·
  <a href="docs/INFORME_TECNICO.md"><b>Informe técnico</b></a>
</p>

# Vigía · radar de anomalías en las ventas diarias

Prototipo para el reto **Restaurant Brands Europe** de **IndesIAhack 2026**. Con las ventas diarias de 541
restaurantes de Burger King en España, Vigía marca cada **restaurante · canal · día** que se sale de lo habitual sin
que lo explique el calendario ni un movimiento de toda la red, lo prioriza y se lo explica a Operaciones en su idioma:
español, portugués, italiano o inglés.

> «Queremos saber antes qué restaurante, canal o periodo se está desviando, cuánto importa y por qué merece revisión.»

<p align="center"><img src="docs/media/portada.gif" width="100%" alt="Portada de Vigía: el mapa de la red con las regiones que tienen alertas abiertas latiendo; al pulsar una región, el mapa se acerca a sus locales"></p>

| El reto pide | Vigía entrega | Dónde |
|---|---|---|
| `anomalias.csv`: una fila por restaurante, canal y día anómalo, con tipo y score | Detección diaria con XGBoost entrenado sobre nuestra definición de anomalía; pasa el validador oficial | `reto.py`, `clasificador.py` |
| No contar los días que tienen explicación | Festivos, vísperas, fechas especiales, aperturas, cierres, reformas, canales pequeños y días compartidos por la red | `explicados.py`, `reto.py` |
| Priorizar por impacto | Prioridad diaria de 0 a 100 con euros, rareza y urgencia | `prioritize.py` |
| Explicar sin «caja negra» | Explicación, recomendación y detalle en lenguaje de negocio, con las cifras de la alerta | `explain.py` |
| Front con IA generativa | Aplicación web con el día simulado, detalle de cada alerta y un chat que consulta los datos con herramientas y comprueba sus cifras | `web/`, `api.py`, `chat.py`, `genai.py` |
| Métricas del reto (F1, precision@100) | Métricas del enunciado, validación temporal y banco con anomalías inyectadas | `evaluate.py`, `evaluar.py`, `banco.py` |

## Reproducir desde cero

**Requisitos.** Python 3.10 o superior (probado con 3.11 en un portátil con Windows 11 y 16 GB de RAM) y git. Sin GPU
ni internet para la detección; la IA generativa es opcional. Las versiones exactas probadas están en `requirements.txt`.

**1. Código y dependencias**

```bash
git clone https://github.com/cmartinezmeco/Restaurant-Brands-Europe.git
cd Restaurant-Brands-Europe
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
```

**2. Los datos del reto.** No están en el repositorio. Copia en `data/rbe/` los ficheros del zip de estudiantes:

```
data/rbe/
  ventas_diarias.csv      ventas y tickets por restaurante, canal y día
  restaurantes.csv        maestro de restaurantes
  calendario.csv          calendario por provincia
  validar_entrega.py      el validador oficial de la entrega
```

`data/rbe/` y `outputs/` están en `.gitignore`: ni los datos ni lo que se genera con ellos se suben.

**3. Todo el flujo**

```bash
make todo                            # Linux, macOS o Git Bash con make
python scripts/reproducir.py         # lo mismo sin make (Windows), después del paso 1
```

Comprueba los tres CSV y `validar_entrega.py` antes de ejecutar la detección. Si falta algún fichero, enumera
todos los ausentes y se detiene. Con los cuatro ficheros, detecta, prepara la web, valida `anomalias.csv` y pasa
las pruebas. Al terminar:

- `outputs/anomalias.csv`: la entrega (termina en «ENTREGA VÁLIDA»).
- `outputs/vigia_app.html`: la aplicación en un solo fichero; se abre con doble clic, sin servidor ni internet.
- `outputs/rbe/`: lo que lee `vigia servir`: las mismas alertas de la entrega, con sus series y su prioridad.

**4. La aplicación:** `vigia servir` y abre http://localhost:8000. Con la IA configurada (ver más abajo), el chat
redacta con IA; sin ella, responde con plantillas.

### Comandos

| Orden | Para qué | Tiempo medido |
|---|---|---|
| `vigia detectar` | Detecta con XGBoost y escribe `outputs/anomalias.csv`, los tipos de alerta (`outputs/tipos_alerta.csv`), la aplicación y lo que lee `vigia servir` | 3 min |
| `python data/rbe/validar_entrega.py outputs/anomalias.csv` | Valida la entrega con el validador oficial | menos de 1 s |
| `vigia hoy` | Simula el cierre de cada día solo con su pasado, para backtesting → `outputs/simulacion/`; no alimenta la app | 33 s |
| `vigia servir` | La aplicación en http://localhost:8000, con el chat y la API | al momento |
| `vigia evaluar` | Validación temporal: entrena hasta el 30/09/2025 y mide el último año → `outputs/evaluacion.json` | 2 min |
| `vigia banco` | Banco de pruebas con anomalías inyectadas y las métricas del reto → `outputs/rbe/banco.json` | 20 s |
| `vigia calibrar` | Elige los umbrales de la definición con validación temporal | — |
| `vigia tipos --ventaja` | Cuántos días antes avisa Vigía que una revisión semanal → `outputs/rbe/ventaja.json` (necesita `vigia detectar`) | 1 min 30 s |
| `vigia tipos --banco` | Mide los cambios de nivel, de tendencia y de zona con cambios inyectados → `outputs/rbe/banco_tipos.json` | 1 min 20 s |
| `pytest -q` | Las pruebas, con datos inventados (las de navegador necesitan Playwright) | 2-5 min |

Cada orden de `make` tiene su objetivo: `make detectar`, `make validar`, `make hoy`, `make evaluar`, `make banco`,
`make test` y `make servir`. **`make evaluar` se ejecuta tras cambiar los umbrales, las variables o el modelo**, para
comprobar que el detector sigue reproduciendo la definición; no hace falta para generar la entrega.

Tiempos medidos el 26/11/2026 en un portátil con Windows 11 y Python 3.11, con los datos completos del reto.

### Semillas y versiones

- **Mismo resultado en cada ejecución.** El XGBoost usa semillas fijas (`random_state` 0 a 3, una por bloque de la
  validación cruzada); el banco de pruebas, la semilla 7; las anomalías inyectadas de la calibración, la 0. Dos
  ejecuciones de `vigia detectar` dan un `anomalias.csv` idéntico byte a byte (huella sha256 que empieza por
  `b9966b28c67a5ab8`).
- **Versiones.** `requirements.txt` fija las versiones probadas; `pyproject.toml` declara los mínimos para instalar
  el paquete en otros entornos. Los umbrales de la definición están en `config/rbe.yaml`.

### En Databricks

[`notebooks/vigia_databricks.py`](notebooks/vigia_databricks.py) reproduce la entrega en la plataforma: instala el paquete desde el repositorio, lee los datos del volumen, genera `anomalias.csv` con `vigia detectar`, lo valida con el validador del reto y enseña las primeras alertas. Las rutas van en los widgets y no necesita claves. Imprime la huella sha256 del fichero para compararla con la ejecución local. La web no se monta en Databricks.

## Cómo funciona

1. **Datos** (`io.py`): un panel de fechas × restaurante·canal con ventas y tickets. Un día sin fila queda vacío,
   nunca a cero, y cada local usa el calendario de su provincia.
2. **Días con explicación** (`explicados.py`): festivos, vísperas, fechas especiales, aperturas, cierres, reformas y
   canales pequeños no pueden ser anomalía, como pide el enunciado.
3. **Lo habitual** (`reto.py`): la mediana del mismo día de la semana en las 4 semanas anteriores, ajustada por cómo
   se mueve ese día toda la cadena en ese canal. Solo mira al pasado.
4. **Definición de anomalía** (`reto.py`): un cambio extremo para esa serie (más de 4 veces su variación propia) en
   un día sin explicación. Si se desvía a la vez una parte grande de una comunidad o de España, es
   un **día compartido**: un aviso de red, no una alerta por local.
5. **Detector** (`clasificador.py`): un XGBoost aprende esa definición con validación cruzada por bloques de tiempo;
   cada día lo decide un modelo que no ha visto su bloque. El score de `anomalias.csv` es su probabilidad.
6. **Prioridad, explicación y chat** (`prioritize.py`, `explain.py`, `chat.py`): prioridad de 0 a 100, explicación y
   recomendación por canal, y un chat que consulta los datos con herramientas y no puede dar cifras que no salgan de ellas.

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
| <img src="docs/media/red.gif" alt="La red en modo oscuro: el mapa rebobina día a día, a doble velocidad y paso a paso"> | <img src="docs/media/captura-alertas.jpg" alt="Alertas: los cambios sostenidos y los días atípicos abiertos, en tarjetas con su gráfico"> |
| **La red.** El mapa rebobina para ver cuándo habría avisado Vigía: a ×1, ×2 o ×4, día a día o semana a semana, o saltando a una fecha del calendario. | **Alertas.** Primero los cambios sostenidos que siguen abiertos y después los días atípicos, cada uno con su gráfico frente a lo habitual y el impacto en euros. |
| <img src="docs/media/captura-hoy-oscuro.jpg" alt="Portada en modo oscuro"> | <img src="docs/media/captura-hoy-movil.jpg" alt="Portada en el móvil" width="45%"> |
| **Claro y oscuro.** Toda la aplicación tiene los dos modos. | **En el móvil.** Una columna y barra de pestañas abajo; el detalle ocupa la pantalla. |

Las capturas y los GIF están grabados con los datos del reto, con las cifras y los códigos de restaurante tapados
(«•»), porque los datos de RBE no se publican. Se regeneran con `scripts/capturas.py` y `scripts/gifs_readme.py`.

Las vistas:

- **Hoy**: el centro de mando del día simulado. Fecha con día anterior y siguiente, el mapa (color de los últimos
  7 días y locales con alerta ese día), las cifras del día, el briefing en baraja, «Qué mirar hoy» de más a menos
  prioridad, los días compartidos aparte, la red día a día y la bandeja de tareas. Las alertas son las de la entrega:
  es un análisis retrospectivo, así que la variabilidad de cada serie se mide con todo el periodo.
- **Alertas**: en tarjetas o como histórico paginado con filtros por fechas, comunidad, provincia, canal y
  restaurante, orden por prioridad, impacto, score o fecha, y descarga en CSV.
- **Detalle de una alerta**: ventas y tickets frente a lo habitual con su margen normal, los días que no se evalúan
  y las alertas marcadas; comparativa con semanas anteriores, otros canales y comparables; por qué no es ruido;
  prioridad y euros; qué conviene revisar con el plan de la IA; pregunta al chat; y valoración.
- **La red**: mapa con rebobinar, cada tipo de local frente a lo habitual y la matriz por niveles.
- **Tareas**: los pasos de los planes aceptados, de «Pendiente» a «Hecho».
- **Ajustes y ayuda**: idioma, tema, sonido, pesos de la prioridad y una guía rápida.

Más un asistente (el robot con delantal de abajo a la derecha, o la tecla `/`). `vigia detectar` genera el fichero único;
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

**Chat con herramientas (`/api/copilot`).** Con la IA configurada, el chat no recibe una tabla: el modelo pide
herramientas (resumen del día, buscar alertas, detalle, serie, comparar canales o restaurantes, ranking, calendario,
glosario), Vigía las ejecuta y le devuelve el resultado como datos. Como mucho 4 consultas y 45 s por pregunta;
recuerda los últimos turnos («¿y en domicilio?»); toda cifra tiene que salir de lo consultado y cada alerta que cite,
existir. Si no, se le pide una corrección y, si vuelve a fallar, responde la plantilla. En la web se ve qué consultó,
si lo redactó la IA y, según la herramienta, tarjetas que abren el detalle y un gráfico o una tabla pequeña. Cada
pregunta deja una línea en `outputs/chat_registro.jsonl` (local) con herramientas, tiempo, tokens y control.

La IA redacta, no calcula: recibe fichas de hechos ya verificados y cada respuesta pasa un control que descarta
cualquier cifra que no esté en esas fichas. Si falla la red o el control, se muestra la explicación de plantilla.
Con `vigia servir` y la IA configurada, en la aplicación la IA explica cada alerta, responde al asistente y a las
preguntas sobre una alerta, y rehace el plan con la indicación que se le escriba, siempre en el idioma de la interfaz.

## Resultados verificados

Las pruebas se hicieron en local con los datos del reto. **El F1 real de la entrega sigue sin determinarse.**
Las cifras son de una sola ejecución del código actual (`e3cf5ca`, 26/11/2026); el
método, todas las cifras y de qué ejecución sale cada una están en el [informe técnico](docs/INFORME_TECNICO.md).

- **La entrega es válida.** `anomalias.csv` pasa el validador oficial: 6.010 alertas, 3.370 caídas y 2.640 subidas, en
  517 de los 541 restaurantes. Además, 16 avisos de día compartido.
- **El detector reproduce la definición fuera de muestra.** En la validación temporal (`vigia evaluar`: entrena hasta
  el 30/09/2025 y mide el último año), el sistema da F1 1,000; sin el filtro final de eventos generales, 0,964. La regla
  sencilla del enunciado (±50 % frente al mismo día de las 4 semanas anteriores) se queda en 0,149 en ese mismo año.
  Este F1 mide cuánto reproduce el sistema nuestra definición de anomalía.
- **Las trampas no saltan.** Con 600 anomalías inyectadas, la definición da alerta en 13 de 1.284 días trampa
  (festivos, canales pequeños, días compartidos y derivas lentas); la regla sencilla, en 383.
- **Las 100 primeras, contrastadas con referencias que el detector no usa:** 67 claras, 11 dudosas, 21 con posible
  problema de registro y 1 de canal pequeño ([`docs/REVISION_ALERTAS.md`](docs/REVISION_ALERTAS.md)).
- **El chat se ciñe a los datos.** Con Claude Sonnet 5.5 y 25 preguntas de prueba: las 15 normales usaron la
  herramienta esperada, reconoció el límite en las 5 sin datos y rechazó las 5 trampas
  ([`docs/USO_RESPONSABLE_IA.md`](docs/USO_RESPONSABLE_IA.md), `scripts/evaluar_chat.py`).

## Limitaciones

- **Sin etiquetas reales.** La definición de anomalía es nuestra y desconocemos el F1 con etiquetas reales.
  Los umbrales se han elegido con validación temporal y anomalías inyectadas.
- **Registro incompleto en la cabeza del ranking.** Días con 1 o 2 tickets suben a lo alto: 21 de las 100 primeras
  son posibles problemas de registro, y 550 alertas tienen la puntuación del puesto 100 o más.
- **Lo habitual mira 4 semanas atrás.** Un cambio de nivel sostenido acaba pareciendo normal pasadas unas semanas; el
  detalle avisa con «ya venía bajando o subiendo», pero la entrega solo marca días.
- **Importes escalados.** Los euros están escalados por restaurante: entre locales distintos se comparan porcentajes.
- **Un país y una marca.** Los datos del reto son de Burger King en España; Portugal, Italia y las otras marcas se
  pueden cargar, pero no se han probado con datos reales.
- **La IA depende del servicio.** Sin clave, sin red o si el control de cifras la rechaza, se responde con plantillas.

## Estructura

```
config/default.yaml, rbe.yaml   umbrales comentados; rbe.yaml, los del reto (bloque `reto`)
src/vigia/
  io.py                    carga, calendario por provincia y panel fechas × series
  explicados.py            días con explicación y días compartidos
  reto.py                  lo habitual, definición de anomalía, contexto previo y entrega
  clasificador.py          XGBoost que aprende la definición (validación cruzada por bloques)
  prioritize.py            prioridad diaria y de episodios
  explain.py               explicación, recomendación y detalle, en 4 idiomas
  salida_app.py            lo que lee la API, sacado de la misma detección que la entrega
  simulacion.py            cierre día a día solo con el pasado, para backtesting (`vigia hoy`)
  api.py, contrato.py      la API del día simulado y su contrato de datos
  herramientas.py, chat.py herramientas de datos del chat y el chat con memoria y control de cifras
  genai.py                 proveedores de IA y control de cifras
  evaluate.py, evaluar.py  métricas del reto y validación temporal
  banco.py, calibrar.py    banco con anomalías inyectadas y calibración de umbrales
  grupos.py                desviaciones que se repiten en varios locales
  tipos.py                 día atípico, cambio de nivel, cambio de tendencia y movimiento de zona (docs/TIPOS_ALERTA.md)
  reto_web.py, web.py, montaje.py, web/   aplicación web (HTML, CSS y JS por vistas, sin compilar) y servidor
  cli.py                   la línea de comandos `vigia`
scripts/reproducir.py      el flujo de `make todo` sin make
scripts/revisar_alertas.py contraste de las 100 primeras alertas (solo recuentos)
scripts/evaluar_chat.py    evaluación del chat con 25 preguntas
notebooks/                 la entrega en Databricks
docs/                      informe técnico (incluye el modelo), arquitectura, contrato, calibración, diccionario de negocio, uso responsable de la IA
tests/                     pruebas con datos inventados (motor, API, chat, entrega y navegador)
```
