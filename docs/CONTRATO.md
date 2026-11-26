# Contrato de datos

El acuerdo entre detección, web y chatbot: qué forma tiene una alerta diaria y qué devuelve cada punto de la API. La
versión que manda es `src/vigia/contrato.py`; este documento la explica. Los ejemplos de `tests/fixtures/` son
**inventados** (restaurantes R901 a R905, que no existen en el reto) y sirven para avanzar sin esperar al resto.

## Cómo se usa

```python
from vigia import contrato
contrato.validar_alerta(alerta)                           # [] si cumple; si no, la lista de problemas
contrato.validar_respuesta("dia", respuesta, "2026-09-30")  # forma, coherencia y nada posterior al día simulado
contrato.validar_peticion("serie", {"restaurante": "R901", "canal": "sala"})
contrato.alerta_id("R901", "sala", "2026-09-30")          # R901-sala-20260930
```

- **Quien produce** (detección, prioridad, explicación, API, herramientas) valida su salida en sus tests.
- **Quien consume** (web, chat) trabaja con `tests/fixtures/*.json`: `alertas`, `restaurantes`, `series` y un ejemplo
  de cada respuesta.
- **Para cambiar el contrato:** `contrato.py`, este documento y los ejemplos (`python tests/fixtures/generar.py`) en el
  mismo PR, avisando al equipo. Un campo que no está en el contrato es un error; uno opcional puede no venir.

## Alerta diaria

Una por restaurante, canal y día.

| Campo | Tipo | Qué es |
|---|---|---|
| `alerta_id` | texto | restaurante-canal-AAAAMMDD; lo construye `alerta_id()` |
| `restaurante_id` | texto |  |
| `canal` | texto: `sala`, `domicilio`, `autoking` |  |
| `fecha` | fecha | Día de la desviación |
| `tipo` | texto: `caida`, `subida` | Por debajo o por encima de lo esperado |
| `score` | número | Seguridad de la alerta; mayor es más segura. Ordena anomalias.csv |
| `metrica` | texto: `ventas`, `tickets`, `ambas` | Qué se desvía |
| `ventas` | número | Ventas del día, en € escalados |
| `ventas_esperadas` | número | Ventas habituales de ese día |
| `tickets` | entero | Tickets del día |
| `tickets_esperados` | número | Tickets habituales de ese día |
| `desviacion_pct` | número | Desviación, en %, de la métrica que manda; con «ambas», la de ventas |
| `impacto_eur` | número | ventas − ventas_esperadas. En una subida solo de tickets puede ser negativo |
| `prioridad` | texto: `alta`, `media`, `baja` | Orden de negocio: euros, rareza y urgencia |
| `prioridad_puntos` | número (0 a 100) | La misma prioridad de 0 a 100, para ordenar |
| `urgencia` | texto: `alta`, `media`, `baja` | Días seguidos, varios canales y repetición reciente |
| `confianza` | texto: `alta`, `media`, `baja` |  |
| `estado` | texto: `nueva`, `continua`, `repetida` | Frente a los 28 días anteriores |
| `motivos` | lista | Por qué no es ruido |
| `explicacion` | texto | Versión larga: qué pasó, frente a qué, por qué no lo explica el calendario ni la red |
| `explicacion_corta` | texto | Una frase, para la lista |
| `recomendacion` | texto | Qué conviene revisar; siempre como hipótesis |
| `desglose_prioridad` | objeto · opcional | Partes de la prioridad (nombre -> puntos) |
| `canales_afectados` | lista: `sala`, `domicilio`, `autoking` · opcional | Otros canales del local con alerta ese día |
| `dias_seguidos` | entero · opcional | Días consecutivos con alerta hasta hoy, este incluido |
| `contexto` | texto o null · opcional | Si el local ya venía bajando o subiendo |

Cada motivo: `regla`, `descartado`, `texto`. Reglas: `calendario`, `apertura`, `cierre`, `reforma`, `compartido`, `pequeno`, `variabilidad`, `comparables`; las seis primeras
son las de `explicados.py`.

Coherencia que se comprueba:

- `alerta_id` corresponde a su restaurante, canal y fecha.
- `impacto_eur` es `ventas − ventas_esperadas`.
- `desviacion_pct` es negativa en una caída y positiva en una subida, y sale de la métrica que manda (margen de 1 punto
  por el redondeo).
- `score` y `prioridad` son cosas distintas: `score` dice lo segura que es y ordena `anomalias.csv`; `prioridad` dice
  cuánto importa y ordena la web.

### Quién rellena cada campo

| Campos | Módulo | Issue |
|---|---|---|
| Identificación, `tipo`, `score`, `metrica`, reales, esperados, `desviacion_pct`, `confianza`, `contexto` | `detect.py` | 31 |
| `impacto_eur`, `prioridad`, `prioridad_puntos`, `desglose_prioridad`, `urgencia`, `canales_afectados`, `dias_seguidos` | `prioritize.py` | 37 |
| `motivos`, `explicacion`, `explicacion_corta`, `recomendacion` | `explain.py` | 38 |
| `estado` | `simulacion.py` | 39 |

### anomalias.csv

| Columna | Campo de la alerta |
|---|---|
| `restaurante_id` | `restaurante_id` |
| `canal` | `canal` |
| `fecha` | `fecha` |
| `tipo` | `tipo` |
| `score` | `score` |
| `impacto_estimado_eur` | `impacto_eur` |
| `prioridad` | `prioridad` |
| `explicacion` | `explicacion` |
| `recomendacion` | `recomendacion` |

## API

Todas menos `estado` aceptan `fecha` (el día simulado; por defecto, el último con datos) y **ninguna devuelve nada posterior**. Con `?`,
opcional. Las fechas van en AAAA-MM-DD y los números, sin redondear para pantalla.

| Punto | Recibe | Devuelve |
|---|---|---|
| `GET /api/estado` | — | `servidor`, `ia`, `proveedor`, `modelo`, `dia_simulado`, `primera_fecha`, `ultima_fecha`, `sinteticos` |
| `GET /api/dia` | `fecha`? | `dia_simulado`, `resumen`, `alertas`, `avisos_red`, `grupos` |
| `GET /api/historico` | `fecha`?, `desde`?, `hasta`?, `comunidad`?, `provincia`?, `canal`?, `tipo`?, `prioridad`?, `buscar`?, `orden`?, `pagina`?, `por_pagina`? | `dia_simulado`, `total`, `pagina`, `por_pagina`, `alertas` |
| `GET /api/serie` | `fecha`?, `restaurante`, `canal`, `desde`?, `hasta`? | `dia_simulado`, `restaurante_id`, `canal`, `puntos` |
| `GET /api/red` | `fecha`?, `desde`?, `hasta`? | `dia_simulado`, `puntos`, `locales` |
| `GET /api/restaurante` | `fecha`?, `id` | `dia_simulado`, `restaurante`, `ultimas_alertas` |
| `POST /api/copilot` | `fecha`?, `pregunta`, `alerta_id`?, `idioma`?, `historial`?, `tareas`? | `dia_simulado`, `texto`, `origen`, `aviso`, `herramientas`, `tarjetas`, `grafico` |
| `POST /api/feedback` | `fecha`?, `alerta_id`, `valor` | `guardado` |

Si algo falla, código 400 (petición), 404 (no existe) o 503 (faltan datos) y `{"error": …, "que_hacer": …}`.

- **estado** mantiene `servidor`, `ia`, `proveedor` y `modelo`, que ya usa la web.
- **dia**: `alertas` de más a menos prioridad. `avisos_red` son los días compartidos; no son alertas de un local.
  `grupos` son los patrones en varios locales (`grupos.py`), caídas o subidas: alertas del día y de los dos anteriores con el mismo canal,
  sentido y motivo y algo en común (provincia, comunidad, tipo de local, tamaño o ubicación), con un mínimo de locales
  y que destacan frente a lo esperable por azar. Cada alerta suma en un solo grupo y la entrega no cambia. Umbrales en
  el bloque `grupos` de `config/default.yaml`.
- **historico**: por páginas. `orden`: `prioridad`, `impacto`, `score`, `fecha`; siempre de mayor a menor.
- **serie**: un punto por día, sin saltos. Sin ventas ese día, `ventas` y `tickets` son null. Las bandas son
  `[inferior, superior]`. Si un día no se evalúa, `motivo_exclusion` lo dice en lenguaje de negocio.
- **red**: toda la red día a día, sin saltos; sin rango, los últimos 90 días hasta el día simulado. Las ventas y lo
  habitual se suman solo en los días que se pueden comparar (evaluables, con ventas y con referencia). `locales` dice
  cómo va cada restaurante en los 7 días hasta el día simulado y cuántas alertas tiene ese día: es lo que pinta el
  mapa de la vista Hoy.
- **restaurante**: `provincia` y `comunidad` son null en los locales sin datos de maestro. Los códigos (`fs`, `il`…)
  viajan tal cual; la web los traduce.
- **copilot**: `historial` lleva los turnos anteriores (`rol`: `persona` o `vigia`). `tareas` lleva las tareas de la
  app, que viven en el navegador (`texto`, `estado`: `pend`, `curso` o `hecho`, y `alerta_id`), para poder preguntar
  por ellas. La respuesta dice qué consultó
  (`herramientas`), si redactó la IA o la plantilla (`origen`) y, si hace falta, trae `tarjetas` y un `grafico`.
- **feedback**: valores `util`, `conocida`, `ruido` o vacío para retirarla.

`/api/explicar`, que hoy usa el detalle, queda fuera: la explicación ya viene en cada alerta.

`vigia servir` ofrece estos endpoints en `127.0.0.1`. La API consulta los Parquet que `vigia detectar` genera en
`outputs/rbe/`. `vigia hoy` mantiene por separado el backtesting en `outputs/simulacion/`. Si faltan todas las tablas
del histórico servido, la API usa los ejemplos
del contrato y lo indica en `/api/estado` con `sinteticos: true`. Un histórico incompleto devuelve
503 con el comando para regenerarlo. Las series sin rango explícito devuelven los últimos 28 días
disponibles hasta el día elegido y la ficha devuelve las 10 últimas alertas.

La interfaz actual pide su JSON a `/api/interfaz` después de cargar el HTML. Las nuevas vistas
pueden consultar directamente los endpoints de la tabla. El HTML autónomo del detector conserva una selección de alertas y su contexto para abrirlo sin servidor. Si faltan las salidas de
`vigia detectar`, la API sigue disponible y la página indica cómo preparar la interfaz.

### Piezas

- **resumen**: `alertas`, `alertas_altas`, `eur_por_debajo`, `eur_por_encima`, `restaurantes_revisados`, `restaurantes_con_alerta`
- **avisos_red**: `ambito`, `canal`, `tipo`, `restaurantes`, `texto`
- **grupos**: `grupo_id`, `canal`, `tipo`, `motivo`, `ambito_tipo`, `ambito`, `ambito_texto`, `locales`, `comparables`, `parte_pct`, `esperados_por_azar`, `probabilidad_azar`, `eur_conjunto`, `pct_medio`, `dias`, `locales_hoy`, `crece`, `puntos`, `cuadrante`, `restaurantes`, `por_local` (`restaurante_id`, `eur`, `dias`), `alertas`, `texto`, `recomendacion`
- **restaurante**: `restaurante_id`, `marca`, `comunidad`, `provincia`, `tipologia`, `tamano`, `ubicacion`, `canales`
- **puntos**: `fecha`, `ventas`, `ventas_esperadas`, `ventas_banda`, `tickets`, `tickets_esperados`, `tickets_banda`, `evaluable`, `motivo_exclusion`, `alerta_id`
- **puntos de red**: `fecha`, `ventas`, `ventas_esperadas`, `desviacion_pct`, `restaurantes`, `alertas`, `caidas`, `subidas`
- **locales**: `restaurante_id`, `desviacion_pct`, `alertas`
- **herramientas**: `nombre`, `argumentos`
- **grafico**: `tipo`, `titulo`, `unidad`, `etiquetas`, `series`

## Comandos

`vigia hoy --fecha AAAA-MM-DD` consulta la simulación al cierre del día. Sin fecha usa el último día
con registros. La primera ejecución precalcula el histórico y `--recalcular` lo vuelve a calcular.
`--json` escribe la respuesta del contrato de `/api/dia`.

La detección genera `alertas.parquet`, `series.parquet`, `restaurantes.parquet`, `dias.parquet` y
`avisos_red.parquet` en `outputs/rbe/`. También guarda `cambios.parquet` para las consultas del chat sobre
cambios sostenidos y zonas. `vigia hoy` genera sus propias tablas de backtesting en `outputs/simulacion/`.
La API filtra las tablas fechadas hasta el día solicitado, obtiene los canales de `series.parquet`
y completa los huecos con nulos al responder. Las fechas usan AAAA-MM-DD. Estos ficheros se guardan en local.

El patrón y su variabilidad se ajustan con los días anteriores. La comparación de la red usa la foto
observada al cierre de ese día. La simulación aplica la exclusión por reforma a partir de la
reapertura observada, ya que la fecha de cierre en el maestro se deduce retrospectivamente.

Para generar y validar la entrega oficial, ejecuta `vigia detectar` y
`python data/rbe/validar_entrega.py outputs/anomalias.csv`. El [flujo reproducible](../README.md#reproducir-desde-cero)
comprueba los tres CSV de entrada y el validador antes de arrancar la detección.

## Herramientas del chat

`src/vigia/herramientas.py`: lo único con lo que el chat consulta datos. El modelo elige herramienta y parámetros; las
cifras las calcula el módulo.

| Herramienta | Para qué |
|---|---|
| `resumen_dia` | Cifras y alertas principales de un día |
| `buscar_alertas` | Alertas con filtros, por prioridad (28 días por defecto) |
| `detalle_alerta` | Todo lo que se sabe de una alerta |
| `serie_restaurante` | Evolución de un restaurante y canal frente a lo habitual |
| `comparar_restaurantes` | De 2 a 5 locales en un canal, en % |
| `comparar_canales` | Los canales de un local |
| `ranking` | Dónde se concentran las alertas |
| `estado_calendario` | Si el calendario explica un día en una provincia |
| `definir_termino` | Vocabulario de Vigía |
| `buscar_cambios` | Cambios de nivel, tendencia y movimientos de zona con filtros |
| `estado_red` | Evolución semanal de la red frente a lo habitual |
| `patrones_dia` | Patrones en varios locales para el día consultado |
| `dias_compartidos` | Avisos de eventos generales dentro del periodo |
| `mis_tareas` | Tareas que envía la app y su estado |

```python
from vigia.herramientas import Fuente, Herramientas, esquemas, respaldo
h = Herramientas(Fuente.desde_ejemplos("tests/fixtures"), dia="2026-09-30")
r = h.ejecutar("buscar_alertas", {"canal": "domicilio"})   # datos, texto, fuentes, tarjetas, grafico y aviso
```

- `chat.py` presenta las herramientas al modelo y comprueba las cifras y los identificadores con `respaldo(r)`.
- Con datos reales, `api.py` construye la fuente a partir de las tablas que escribe `salida_app.py`. El navegador
  aporta las tareas que se pueden consultar en esa petición.
- El corte del día simulado se hace al crear `Herramientas`: lo posterior no entra.
- Una petición imposible vuelve con `aviso`, nunca con un error. Máximo 20 filas y 180 días.
