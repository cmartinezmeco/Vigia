# Informe técnico · Vigía con los datos de RBE

Método, supuestos, métricas, limitaciones, paso a producción y controles contra falsos positivos del detector que
genera `anomalias.csv` con los datos del reto (Burger King España, 541 restaurantes, sala, domicilio y autoking). Es el
único informe técnico del proyecto: recoge también el modelo y, como anexo, qué fue el prototipo con datos
sintéticos.

> **De dónde sale cada cifra.** Toda cifra lleva entre corchetes la ejecución de la que sale. Todas son del mismo
> código (`e3cf5ca`) y del mismo día; están en el [anexo A](#anexo-a-ejecuciones-de-las-que-salen-las-cifras). Aquí
> solo hay recuentos agregados: ninguna fila de los datos de RBE, ningún identificador de restaurante y ningún importe
> de un local concreto. Los ejemplos son inventados.

## En resumen

- **Unidad:** restaurante · canal · día, del 05/08/2023 al 30/09/2026. Julio de 2023 solo sirve de histórico.
- **Qué es una anomalía:** una regla explícita (la *definición*). Un día es anomalía si se aparta de lo esperado más de
  4 veces la variabilidad habitual de ese local y canal, el calendario no lo explica y no le pasa a la vez a buena
  parte de su comunidad o de España.
- **Quién decide las alertas:** un XGBoost que aprende esa definición a partir del contexto del día. Su probabilidad
  es el `score` de la entrega. Los días en que se mueve media zona a la vez se apartan al final como avisos de red.
- **Resultado de la entrega:** 6.010 alertas en 3,2 años (3.370 caídas y 2.640 subidas) en 517 de los 541
  restaurantes: unas 5,2 al día en toda la red. Además, 16 avisos de día compartido [E].
- **Tres formas de medir, que no son intercambiables:** el modelo frente a la definición (validación temporal), la
  definición frente a anomalías que inyectamos nosotros (banco de pruebas) y una revisión de las 100 primeras
  alertas con referencias que el detector no usa. No hay etiquetas reales: **ninguna de las tres es un F1 frente a
  anomalías confirmadas por RBE**.

| Medida | Resultado | Qué dice |
|---|---|---|
| Validación temporal (4.1) | F1 **1,000** del sistema; 0,964 sin el filtro de eventos generales; regla sencilla 0,149 [V] | El modelo aplica bien nuestra definición en un año que no ha visto |
| Banco de pruebas (4.2) | Recall 0,438; precisión sin las alertas previas 0,806; 13 de 1.284 trampas con alerta [B] | La definición encuentra las anomalías grandes y evita casi todas las trampas |
| Revisión del top 100 (4.3) | 67 claras, 11 dudosas, 21 con problema de datos y 1 de canal pequeño [T] | La cabeza del ranking necesita un filtro de registro incompleto y un desempate |

---

## 1. Datos

| | |
|---|---|
| Ventas | 1.377.194 filas restaurante · día · canal; 1.325 series; 1.188 días (01/07/2023 a 30/09/2026) [D] |
| Restaurantes | 541, de los que 11 no tienen ficha en el maestro [D] |
| Calendario | Una fila por provincia y día (48 provincias): festivos, vísperas, puentes, fechas especiales [D] |
| Importes | Escalados por restaurante: sirven para comparar un local consigo mismo, no entre locales |

Decisiones de la carga (detalle en [`DATOS_REALES.md`](DATOS_REALES.md)):

- **Un día sin fila no es un cero.** Es un día sin ventas (cierre, canal sin servicio o dato que falta) y no se
  evalúa. La primera versión lo rellenaba con 0 y cada hueco acababa siendo una falsa caída.
- **El calendario se cruza por fecha y provincia.** Los 11 locales sin ficha no tienen provincia: usan un
  calendario nacional de respaldo (para cada día, el valor de la mayoría de provincias).
- **`tipo_dia` del calendario no se usa para descontar días:** su «víspera» incluye todos los viernes y su
  «festivo», todos los sábados. Los indicadores salen de `tipo_festivo`, `vispera_festivo` y `fecha_especial`.
- **La serie total del restaurante** se calcula para uso interno, pero no se entrega.

### 1.1 Qué datos se usan para qué

| Paso | Periodo | Datos |
|---|---|---|
| Lo esperado de cada día | Las 4 semanas anteriores al día (solo pasado) | Ventas y tickets reales de días no excluidos |
| Variabilidad habitual de cada serie | Todo el periodo, días no excluidos | Desviación de cada día frente a lo esperado |
| Entrenar el modelo de la entrega | Todo el periodo, validación cruzada por bloques de 4 semanas | Etiquetas de la definición |
| Fijar los umbrales de la definición | Todo el periodo, sin etiquetas | Análisis de sensibilidad (apartado 3) |
| Calibrar umbrales con anomalías inyectadas | Ajuste 05/08/2023–31/03/2026; validación 01/04–31/08/2026 | Datos reales con anomalías inyectadas; septiembre de 2026 no se lee |
| Validar el modelo | Entrena hasta 30/09/2025; test 01/10/2025–30/09/2026 | Etiquetas de la definición |
| Banco de pruebas | 05/08/2023–30/09/2026 | Datos reales con 600 anomalías inyectadas y trampas |

### 1.2 Qué días se excluyen y por qué

Son días que el propio enunciado considera explicados: no pueden ser anomalía ni sirven de referencia. Recuento
sobre los 1.340.776 días con ventas del periodo evaluado (cada uno es un restaurante · canal · día); un día puede
tener varios motivos [R].

| Motivo | Regla | Días |
|---|---|---:|
| Festivo de la provincia | `tipo_festivo` con valor | 53.663 |
| Víspera de festivo | `vispera_festivo = 1` | 53.718 |
| Fecha especial | `fecha_especial` con valor | 13.878 |
| Fechas fijas | 24, 25 y 31/12; 1, 5 y 6/1 | 20.858 |
| Apertura o alta del canal | 8 semanas desde el primer día con ventas | 13.406 |
| Cierre o baja del canal | 4 semanas antes del último día con ventas | 1.372 |
| Reforma | ±7 días alrededor de cierres de 7 días o más | 1.678 |
| Canal pequeño | Esperado < 150 € o < 25 tickets | 238.739 |
| **Excluidos (al menos un motivo)** | | **265.548** |
| **Se evalúan** | | **1.075.228** |

Contando también julio de 2023, que solo sirve de histórico, el modelo ve 1.088.294 días [E].

Aparte, los **días compartidos** no se excluyen de antemano: se detectan después (apartado 2.1, condición 3) y salen
como aviso de red en lugar de como alerta de cada local. En esta ejecución hay 16 [E].

---

## 2. Método

Cuatro pasos, siempre en este orden:

| Paso | Qué hace | Quién |
|---|---|---|
| **1. Quitar los días explicados** | Festivos, vísperas, Navidad y Reyes, aperturas, cierres, reformas y canales pequeños (apartado 1.2). Ni la regla ni el modelo los miran. | Reglas del enunciado |
| **2. Etiquetar** | En los días que quedan, la regla marca cuáles son anomalía. Son las etiquetas con las que aprende el modelo. | La definición |
| **3. Decidir** | XGBoost da a cada día su probabilidad de anomalía. Decide las alertas (probabilidad ≥ 0,5) y su orden (`score`). | El modelo |
| **4. Separar los eventos generales** | Si ese día se mueve a la vez buena parte de la comunidad o de España, no es una alerta de cada local sino un aviso de red (`avisos_red.csv`). | Regla de negocio |

```
datos ─► lo esperado (4 semanas × evolución de la cadena) ─► definición: 3 condiciones ─► etiquetas
                                                                                             │
     contexto del día (desviaciones, local, cadena, comunidad, calendario) ─► XGBoost ◄──────┘
                                                                                │
                              filtro de eventos generales ─► anomalias.csv  (score = probabilidad × 100) ─► prioridad, explicación, web
```

### 2.1 La definición (la regla)

Un restaurante · canal · día es anomalía si cumple **las tres condiciones a la vez**:

| # | Condición | Parámetro |
|---|---|---|
| 1 | Cambio **extremo para ese local y canal**, en ventas o en tickets | más de **4 veces** su variabilidad habitual |
| 2 | El día **no está explicado** | apartado 1.2 |
| 3 | **No es un día compartido** | no se desvía a la vez el **25 %** de los locales de su comunidad ni el **5 %** de España (mínimo 8 locales) |

- **Lo esperado** = mediana del mismo día de la semana en las **4 semanas anteriores** (mínimo 3 con dato), como la
  referencia del enunciado, × **evolución de la cadena** ese día y en ese canal (mediana de real / esperado en todos
  los locales con ese canal). Solo usa el pasado y no usa días excluidos. La evolución de la cadena recoge campañas,
  festivos nacionales y la tendencia común.
- **Variabilidad habitual** = rango intercuartílico de la desviación logarítmica de la serie en días normales,
  dividido entre 1,349. Es robusta a los propios atípicos.
- Se miran **ventas y tickets**: la alerta lleva la métrica que más se desvía (la columna `magnitud` de la entrega) y
  el tipo (`caida` o `subida`) sale de su signo. Trabajar en logaritmos hace simétricas las subidas y las caídas.
- **Sin banda de cambio mínimo.** Con el umbral de 4 veces la variabilidad, exigir además un cambio mínimo del 10 %,
  el 20 % o el 30 % no cambia ninguna alerta: superar ×4 ya supone siempre un cambio grande.

**Ejemplo inventado.** Un martes normal, el domicilio de un local espera 1.000 € y 80 tickets y vende 450 € con 35
tickets. En ventas, real / esperado = 0,45: log(0,45) = −0,80. Si su variabilidad habitual es 0,12 en logaritmo (un
±12 %), la desviación son 6,7 veces su variabilidad (condición 1). Es alerta si ese martes no es festivo ni víspera en
su provincia (2) y si no cae a la vez una parte grande de su comunidad (3).

Código: `reto.referencia_historica` y `reto.alertas_historicas`. Umbrales: bloque `reto` de `config/rbe.yaml`.

### 2.2 El modelo de la entrega (XGBoost)

**Por qué un modelo encima de la regla.** La regla es trazable pero dura: un día al 4,1 de rareza entra y uno al 3,9
no. El modelo aprende la definición a partir del contexto de cada día y da una probabilidad continua, útil para
ordenar: un 0,99 es una anomalía clara y un 0,55, un caso al borde que conviene mirar con más cuidado. Es también la
pieza que se reentrena cuando Operaciones marque alertas como «sí era» o «falsa alarma» (apartado 8.3).

| | |
|---|---|
| Qué predice | Probabilidad de que un restaurante · canal · día sea anomalía según la definición |
| Filas | Cada día con ventas no excluido: 1.088.294 [E] |
| Etiquetas | Las de la definición: 6.136 anomalías [E] |
| Variables | Desviación de ventas y tickets frente al último mes y a los dos últimos meses (en % y en unidades de variabilidad propia); variabilidad habitual, nivel de venta esperado, desviación del día anterior y de los otros canales del local; evolución de la cadena en ventas y tickets; número y proporción de locales de la comunidad y de España que suben o bajan ese día; canal, día de la semana y mes |
| Configuración | `XGBClassifier`, 300 árboles, profundidad 6, tasa de aprendizaje 0,08, submuestreo 0,8, peso mínimo por hoja 10; el canal como categoría |
| Entrenamiento de la entrega | Validación cruzada por bloques de 4 semanas repartidos en 4 grupos: cada día lo decide un modelo que no ha visto su bloque |
| Alerta | Probabilidad ≥ 0,5; `score` = probabilidad × 100 |
| Después | Filtro de eventos generales: 330 días que el modelo marca pasan a avisos de red [E] |

Código: `clasificador.py`.

**Por qué el filtro va también a la salida del modelo.** Los modelos de árboles no extrapolan a eventos mayores que
los que vieron al entrenar. Sin el filtro, todas sus falsas alarmas en el test son días de evento general (apartado
4.1.2). Por eso esos días se separan con una regla y se presentan como avisos de red.

**Ojo con lo que significa.** El modelo no descubre anomalías que la definición no conozca: imita la definición
suavizando su borde. En esta ejecución, las 6.010 alertas de la entrega cumplen también la definición [E].
`vigia detectar --sin-modelo` da prácticamente la misma lista. En la ejecución completa, con validación cruzada por
bloques, el modelo reproduce la definición fuera de muestra con F1 0,968 (precisión 0,948, recall 0,989) antes del
filtro [E].

**Variables que más pesan** [V]: el indicador de cambio extremo para el local (64,7 %) y la desviación de tickets
frente al último mes en unidades de variabilidad propia (29,5 %). Ninguna otra pasa del 1 %.

### 2.3 Priorización

El `score` de la entrega es la probabilidad del modelo y **no se toca**: el orden del CSV es el de la detección. Para
Operaciones, la web añade una prioridad del día (`prioritize.priorizar_diarias`):

`prioridad = 100 × (0,5 · impacto + 0,3 · rareza + 0,2 · urgencia)`

- **Impacto**: \|real − esperado\| en euros, saturado: \|€\| / (\|€\| + 2.500 €).
- **Rareza**: veces la variabilidad propia, saturada en 8.
- **Urgencia**: media de tres partes saturadas: días seguidos (3), canales del local afectados el mismo día (3) y
  repeticiones en los 28 días anteriores (2).
- Alta a partir de 60 puntos, media a partir de 35. La web enseña el desglose de cada alerta.

Además, la vista Hoy agrupa las **alertas parecidas en varios locales** (`grupos.py`) cuando su coincidencia es poco
probable por azar (binomial, p < 0,01). No cambia la entrega.

### 2.4 Explicación

Cada alerta lleva un texto de plantilla, determinista (`explain.anotar_diarias`): cuánto se desvía y en qué métrica,
la palanca (tickets o ticket medio, de la identidad ventas = tickets × ticket medio), si ya venía bajando o subiendo,
qué hicieron los otros canales del local, la cadena y los comparables, el calendario cercano y **qué revisar**. Nunca
dice la causa.

El chat de la web usa IA generativa para entender la pregunta, elegir una herramienta de datos y redactar; las cifras
las calculan las herramientas y un control contrasta cada número de la respuesta con lo que devolvieron (apartado 8).

### 2.5 Tipos de alerta para negocio

La entrega solo distingue caída y subida de un día. Para negocio, Vigía separa cuatro tipos (`tipos.py`, detalle y
mediciones en [`TIPOS_ALERTA.md`](TIPOS_ALERTA.md)): **día atípico** (las alertas de la entrega agrupadas en días
seguidos), **cambio de nivel** y **cambio de tendencia** (acumulador CUSUM sobre el patrón causal de `baseline.py`,
descontando a cada local su propia desviación del año anterior en esas semanas) y **movimiento de zona** (una
comunidad entera desviada 3 semanas seguidas). `anomalias.csv` no cambia con esta capa.

En los datos del reto [E]: 5.159 días atípicos, 1.109 cambios de nivel, 431 de tendencia y 18 movimientos de zona;
el último día siguen abiertos 15 cambios de nivel, 16 de tendencia y ninguna zona. Con cambios inyectados en series
reales [Z]: se detecta el 59,2 % de los escalones (aviso a los 15 días, mediana) y el 37,5 % de las rampas (38 días),
y 5 de 6 movimientos de zona (20 días). En los datos sin tocar da 0,68 cambios por serie y año.

**Cuánto antes avisa** [W]. Frente a una revisión semanal con el mismo número de avisos (±27,5 % dos semanas seguidas,
con el mismo «lo habitual»), Vigía avisa antes en el 63,7 % de los cambios de nivel y el 70,5 % de los de tendencia,
una mediana de 3 y 5 días; si la revisión exige tres semanas (±20 %), de 6 y 9 días. Una revisión semanal laxa
(±10 %, dos semanas) avisa antes que Vigía, pero con 6,5 veces más avisos.

---

## 3. Cómo se fijaron los parámetros

| Parámetro | Valor | Justificación |
|---|---|---|
| Ventana de lo esperado | 4 semanas (mínimo 3 con dato) | La misma que la referencia del enunciado; sigue de cerca los cambios de nivel del local |
| Umbral de variabilidad | ×4 | Codo del análisis de sensibilidad: a partir de ahí, la parte de candidatos que cae en eventos generales deja de bajar |
| Banda de cambio mínimo | Ninguna | Con ×4, cualquier banda del 10 al 30 % deja las mismas alertas |
| Días compartidos | 25 % de la comunidad / 5 % de España, mínimo 8 | Proporciones, para que valgan igual en comunidades grandes y pequeñas |

**Análisis de sensibilidad** (`vigia evaluar`, sin etiquetas) [V]. Un día normal se aparta de lo esperado una mediana
del 12,7 %, y el 90 % de los días menos del 34,6 % (1.088.294 días).

| Umbral de variabilidad | ×3 | ×3,5 | **×4** | ×4,5 | ×5 | ×5,5 |
|---|---:|---:|---:|---:|---:|---:|
| Alertas de la definición | 13.635 | 9.726 | **6.136** | 3.931 | 2.750 | 1.978 |
| Candidatos que caen en días compartidos | 37,6 % | 15,2 % | **9,1 %** | 9,0 % | 8,3 % | 8,7 % |
| Un día normal lo supera… | 1 de 50 | 1 de 95 | **1 de 161** | 1 de 252 | 1 de 363 | 1 de 502 |
| …y por puro azar (normal) | 1 de 185 | 1 de 1.075 | **1 de 7.894** | 1 de 73.580 | — | — |

- Por debajo de ×4, gran parte de lo que salta son movimientos de toda una zona: ruido, no problemas del local. A
  partir de ×4 esa proporción se estabiliza en torno al 9 %.
- Las ventas tienen colas mucho más gruesas que una normal: ×4 se supera 49 veces más a menudo de lo que daría el
  azar. Por eso el umbral estadístico va acompañado del filtro de días compartidos.

### 3.1 Calibración con anomalías inyectadas

`vigia calibrar` prueba combinaciones de rareza, día compartido y ventana con el banco de pruebas, con validación
temporal (ajuste hasta el 31/03/2026, validación de abril a agosto de 2026, otras semillas, septiembre sin leer) y una
regla de elección fijada antes de ejecutar. Detalle en [`CALIBRACION.md`](CALIBRACION.md).

La regla propone ser más estrictos (rareza ×5 y días compartidos al 12,5 % y 2,5 %), con F1 del banco en validación de
0,234 a 0,243 [C]. **No se aplica**: el banco cuenta como fallo cada anomalía real sin etiquetar que el detector
encuentra, así que premia avisar poco. El recall baja de 0,435 a 0,274 y, en validación, las trampas con alerta suben
del 1,0 % al 4,7 %.

---

## 4. Resultados

Tres referencias distintas. Cada una responde a una pregunta diferente y ninguna mide el acierto frente a anomalías
confirmadas.

| | Qué mide | Referencia | Periodo y datos |
|---|---|---|---|
| 4.1 Validación temporal | Si el modelo aplica la definición en datos que no ha visto | Etiquetas de la definición | Entrena hasta 30/09/2025; test 01/10/2025–30/09/2026; datos reales |
| 4.2 Banco de pruebas | Si la definición encuentra anomalías conocidas y evita trampas | 600 anomalías inyectadas | 05/08/2023–30/09/2026; datos reales con inyecciones |
| 4.3 Revisión del top 100 | Si las primeras alertas de la entrega tienen sentido | Referencias independientes del detector | Las 100 primeras de la entrega |

**Qué significa cada métrica.** *Precisión*: de las alertas, cuántas son anomalía según la referencia. *Recall*: de
las anomalías de la referencia, cuántas se avisan. *F1*: media armónica de las dos; solo es alta si ambas lo son.
*precision@100*: precisión en las 100 alertas de más confianza, las que Operaciones miraría primero.

### 4.1 El modelo frente a la definición [V]

Partición temporal, siempre por fechas (nunca al azar, para no entrenar con el futuro): el modelo se entrena con
729.035 días hasta el 30/09/2025 (4.088 anomalías según la definición) y se mide en el último año, del 01/10/2025 al
30/09/2026, que no ve nunca: 359.259 días y 2.048 anomalías.

| | F1 | Precisión | Recall | precision@100 | Alertas |
|---|---:|---:|---:|---:|---:|
| **Sistema (XGBoost + filtro de eventos generales)** | **1,000** | 1,000 | 1,000 | 1,00 | 2.047 |
| XGBoost sin el filtro | 0,964 | 0,932 | 1,000 | — | — |
| Regla sencilla (4 semanas, ±50 %) | 0,149 | 0,082 | 0,811 | — | — |

- Por canal, F1 1,000 en sala, domicilio y autoking. Por tipo, 1,000 en caídas y 0,999 en subidas.
- Estable según lo exigente que sea el corte de probabilidad: entre 0,3 y 0,9, precisión 1,00 y recall de 1,00 a 0,98.

**Cómo leerlo.** El 1,000 dice que el sistema aplica nuestra definición en datos nuevos. No dice cuántas alertas son
problemas reales: eso depende de la definición, que se mide en 4.2 y 4.3. Que el modelo la reproduzca tan bien es
también su límite: con una regla fija como verdad, lo mejor que puede hacer es repetirla.

#### 4.1.1 Hiperparámetros

Tres tramos para no usar el test al elegir: entrenamiento hasta 09/2024, elección con 10/2024–09/2025 y test el último
año [V].

| Configuración | F1 en validación |
|---|---:|
| Profundidad 6, 300 árboles, tasa 0,08, hoja 10 (la de la entrega) | 0,9991 |
| Profundidad 4, 200, 0,1, hoja 50 | 0,9988 |
| Profundidad 4, 500, 0,05, hoja 10 | 1,0000 |
| Profundidad 6, 200, 0,1, hoja 10 | 0,9991 |
| Profundidad 6, 500, 0,05, hoja 50 | 0,9993 |
| Profundidad 8, 300, 0,08, hoja 10 | 0,9991 |
| Profundidad 8, 500, 0,05, hoja 50 | 0,9993 |
| Profundidad 10, 300, 0,05, hoja 20 | 1,0000 |

Las ocho quedan a menos de 0,0012 entre sí: el resultado no depende de los hiperparámetros. La que gana en validación
(profundidad 4, 500 árboles) da F1 1,0000 en test, y la de la entrega, 0,9995. No se cambia la de la entrega por una
diferencia de cuatro diezmilésimas.

#### 4.1.2 Dónde se equivoca el modelo

Sin el filtro, el modelo tiene 150 falsas alarmas en el test y **todas** son días de evento general; solo deja de ver
una anomalía [V]. Los eventos más grandes, como el apagón del 28/04/2025, son mayores que casi todo lo que el modelo
ve al entrenar y, como los árboles no extrapolan, trata cada local afectado como una anomalía suelta. Por eso el
filtro va al final.

### 4.2 Banco de pruebas: anomalías inyectadas [B]

`vigia banco` mete en los datos reales 600 anomalías conocidas (caídas y subidas de tres tamaños, en ventas, en
tickets o en ambas, de 1 a 4 días, en días normales) y **trampas** que no deben dar alerta: una bajada compartida por
toda una comunidad, festivos de la provincia con ventas raras, canales muy pequeños y una deriva lenta. Mide con las
métricas del enunciado: acierto si coinciden restaurante, canal, día **y** tipo.

El banco evalúa la definición sobre anomalías inyectadas; para el modelo y el sistema con filtro, véase 4.1. La
referencia es la regla sencilla: mediana del mismo día de la semana de las 4 semanas anteriores y umbral fijo de ±50 %.

Semilla 7: 600 días con anomalía inyectada y 1.284 días trampa (224 de comunidad, 80 festivos, 80 de canal pequeño y
900 de deriva lenta).

| | F1 | Precisión | Recall | Recall en € | Precisión sin las alertas previas | precision@100 sin las alertas previas |
|---|---:|---:|---:|---:|---:|---:|
| **Definición de Vigía** | 0,076 | 0,041 | 0,438 | 0,648 | **0,806** | **0,89** |
| Regla sencilla | 0,005 | 0,002 | 0,502 | 0,633 | 0,003 | 0,00 |

| Trampas con alerta | Comunidad | Festivo | Canal pequeño | Deriva lenta |
|---|---:|---:|---:|---:|
| **Definición de Vigía** | **12 / 224** | **0 / 80** | **0 / 80** | **1 / 900** |
| Regla sencilla | 167 / 224 | 59 / 80 | 79 / 80 | 78 / 900 |

| Recall de la definición por tamaño | Pequeña (−28 a −40 % o ×1,4–1,6) | Media | Grande (−58 a −80 % o ×2,1–3) |
|---|---:|---:|---:|
| | 0,03 | 0,41 | 0,85 |

**Cómo leerlo.**

- **La precisión y el F1 del banco no son la precisión del detector.** Los datos ya traen anomalías reales sin
  etiquetar: el detector encuentra unas 6.000 y el banco solo conoce las 600 que metimos, así que cuenta las demás
  como fallos. Por la misma razón el precision@100 es 0: las 100 primeras son anomalías reales grandes, no las
  inyectadas. Quitando las alertas que ya salían en los datos sin tocar, la precisión es 0,806 y el precision@100,
  0,89.
- **Las anomalías pequeñas casi no se alertan.** Un −30 % en un día rara vez llega a 4 veces la variabilidad propia
  de un local: la definición decide que no merece por sí solo una alerta.
- **La diferencia con la regla sencilla está en las trampas:** la regla salta en tres de cada cuatro días compartidos
  y en casi todos los festivos y canales pequeños. Vigía, en 13 de 1.284 trampas.
- Recall por canal: sala 0,46, autoking 0,41, domicilio 0,38. Caídas y subidas, 0,41 y 0,46.

### 4.3 Revisión de las 100 primeras alertas [T]

Cada alerta del top 100 se contrasta con referencias que el detector no usa: la mediana de las 8 semanas previas sin
días especiales, los otros canales del local, los días contiguos, la misma fecha de años anteriores, el calendario
provincial y el volumen del canal. Detalle en [`REVISION_ALERTAS.md`](REVISION_ALERTAS.md).

| Clasificación | Sala | Domicilio | Autoking | Total |
|---|---:|---:|---:|---:|
| Clara: la referencia independiente confirma la desviación y no se repite en años anteriores | 22 | 33 | 12 | **67** |
| Dudosa | 3 | 5 | 3 | **11** |
| Posible problema de registro | 6 | 6 | 9 | **21** |
| Canal pequeño | 0 | 0 | 1 | **1** |
| Explicada por calendario o día compartido | 0 | 0 | 0 | **0** |

- 95 caídas y 5 subidas. La referencia independiente confirma la desviación en 96 de las 100.
- Ninguna cae en día compartido ni en calendario.
- **El problema de la cabeza del ranking es el registro incompleto:** 29 de las 100 tienen 2 tickets o menos en el día.
  Con la ventana de 4 semanas y sin banda de cambio mínimo, un día con 1 o 2 tickets es lo más extremo que puede
  haber y el modelo lo pone arriba.
- **Empates:** 550 alertas tienen el `score` del puesto 100 (99,99) o más; quién entra en las 100 primeras lo decide el
  desempate (apartado 7).
- «Clara» quiere decir que la desviación se sostiene frente a referencias independientes, no que se conozca la causa
  ni que esté confirmada en tienda. **No es una estimación del precision@100 frente a etiquetas reales.**

---

## 5. Variantes probadas y descartadas

| Variante | Qué pasó | Decisión |
|---|---|---|
| Detector por episodios (patrón esperado en 3 capas, CUSUM para cambios de nivel y tendencia, mercado, Isolation Forest) | La entrega es por día y el F1 del enunciado se cuenta por restaurante · canal · día | Fuera de la detección de la entrega (`deteccion.tipos_activos: [puntual]`); los cambios van como capa aparte (`tipos.py`, apartado 2.5). Anexo B |
| Rellenar con 0 los días sin fila | Cada hueco era una falsa caída | Un día sin fila no se evalúa |
| Lo esperado con vecinos de ±6 semanas (antes y después) y XGBoost como previsión de la venta | Usaba el futuro del propio día y mezclaba previsión con detección | Lo esperado usa solo el pasado; XGBoost pasa a clasificar |
| Regla sencilla (4 semanas, ±50 %) | Frente a la definición, F1 0,149 [V]; en el banco salta en 167 de 224 días compartidos y en 59 de 80 festivos [B] | Solo como referencia |
| Umbral de variabilidad ×3 o ×3,5 | Gran parte de lo que salta son movimientos de toda una zona [V] | ×4, en el codo |
| XGBoost sin filtro final | Todas sus falsas alarmas del test son días de evento general [V] | Filtro de eventos generales también a la salida |

---

## 6. Controles contra falsos positivos

1. **Calendario por provincia** descontado antes de medir: festivos, vísperas, fechas especiales y fechas fijas.
2. **Ciclo de vida del local**: aperturas, altas de canal, cierres, bajas y reformas no se evalúan.
3. **Canales pequeños** fuera: por debajo de 150 € o 25 tickets esperados, un día raro es ruido.
4. **Variabilidad propia**: el cambio tiene que ser extremo para ese local y canal, no para la media de la red. Un ±13 %
   puede serlo en un local muy estable, y un −45 % puede ser normal en un domicilio muy ruidoso.
5. **Evolución de la cadena** en lo esperado: una campaña nacional o un partido mueven lo esperado de todos.
6. **Días compartidos**: si se desvía a la vez buena parte de una comunidad o de España, sale un aviso de red, no una
   alerta por local, también a la salida del modelo (16 en la entrega [E]).
7. **Un día sin fila no es cero.**
8. **Variabilidad propia robusta** (rango intercuartílico): los atípicos de la serie no inflan su propia escala.
9. **Prioridad** para Operaciones: lo pequeño y aislado cae abajo.

**Qué errores pueden seguir apareciendo** (top 100 [T]):

- **Registro incompleto**: días con 1 o 2 tickets, a menudo junto a un día sin registro; 21 de las 100 primeras se
  clasifican como posible problema de registro y 29 tienen 2 tickets o menos. Es el error más frecuente en la cabeza.
- **Cierres o aperturas parciales del local**: todos los canales caen a la vez; en el top 100 pasa en 18.
- **Eventos locales sin calendario** (fiestas patronales, obras, un partido en la ciudad): 8 alertas coinciden con la
  misma fecha de años anteriores.
- **Varias alertas del mismo episodio**: la entrega es por día; las 100 primeras son 90 episodios de 70 locales. La web
  las agrupa.
- **Cambios lentos**: una deriva de semanas entra poco a poco en lo esperado y no se alerta como día atípico. La capa de
  tipos la busca (apartado 2.5).

---

## 7. Limitaciones

1. **No hay etiquetas reales.** Las tres medidas del apartado 4 son aproximaciones: el modelo frente a nuestra propia
   definición, la definición frente a anomalías inventadas y una revisión con reglas. No estiman el F1 ni el
   precision@100 que daría una evaluación con etiquetas de RBE.
2. **Registro incompleto en la cabeza del ranking.** Con la definición actual, los días con 1 o 2 tickets suben a lo
   alto: 21 de las 100 primeras son posibles problemas de registro [T]. Operaciones tiene que saberlo, pero conviene
   avisarlo en la explicación o separarlo antes del orden.
3. **Empates en la cabeza del ranking.** 550 alertas tienen un `score` igual o mayor que el del puesto 100 (el modelo
   satura en 99,99) [T]; quién entra en las 100 primeras lo decide el desempate. Desempatar por tamaño de la
   desviación o por impacto cambiaría el orden de la entrega y habría que medirlo antes con `vigia banco`.
4. **La precisión del banco está sesgada a la baja.** Las anomalías reales sin etiquetar que el detector encuentra
   cuentan como fallos. Por eso se da también la precisión sin contar las alertas que ya salían en los datos sin
   tocar.
5. **Importes escalados por restaurante.** El impacto en euros compara un local consigo mismo. Entre locales hay que
   mirar también la desviación en porcentaje. La prioridad usa euros y por eso puede favorecer a los locales con
   escala mayor.
6. **11 locales sin ficha de maestro.** Sin provincia ni comunidad: usan un calendario nacional de respaldo, así que
   sus festivos autonómicos y locales no se descuentan, y para los días compartidos se agrupan entre ellos en lugar
   de con su comunidad real.
7. **Festivos locales incompletos.** El calendario trae festivos por provincia, no por municipio, ni fiestas
   patronales, ferias o eventos deportivos.
8. **Sin causas.** Una alerta dice qué se ha desviado, cuánto y qué revisar. No puede decir por qué: eso lo confirma
   Operaciones.
9. **Grano diario.** Ni tramo horario ni producto: una caída solo en cenas o por falta de stock de un producto se ve
   diluida en el día.
10. **Cambios de tendencia lentos.** La entrega es diaria y su detector no los busca. Los busca la capa de tipos
    (apartado 2.5), pero las rampas pequeñas se le escapan: detecta el 37,5 % de las inyectadas y avisa a las 5
    semanas, mediana [Z]. Sin un año previo no se evalúan.
11. **Variabilidad medida con todo el periodo.** Es una decisión para un análisis retrospectivo; en producción debe
    medirse solo con el pasado (`reto.ventana_escala`).

---

## 8. Paso a producción y uso responsable de la IA

### 8.1 Quién hace qué

| Se automatiza (reglas, estadística y el modelo) | Redacta la IA generativa | Decide una persona de Operaciones |
|---|---|---|
| Cargar los datos, calcular lo esperado, aplicar la definición, puntuar con el modelo, ordenar, detectar días compartidos y agrupar patrones | Entender la pregunta del chat, elegir la herramienta de datos y redactar la respuesta en lenguaje de negocio | Si la alerta es real, qué la causó, qué hacer y a quién llamar |
| Explicar cada alerta con plantilla y comprobar las cifras de la IA | — | Umbrales, calendario de campañas y eventos locales |

La IA no ve la tabla de ventas: recibe la pregunta y lo que devuelven las herramientas. Cada número de su respuesta se
contrasta con esos resultados; si no tiene respaldo tras un reintento, se muestra la plantilla. Evaluación con 25
preguntas ficticias, límites y supervisión en [`USO_RESPONSABLE_IA.md`](USO_RESPONSABLE_IA.md). Lo que el control no
cubre: una cifra válida atribuida al canal equivocado, o usada para sugerir una causa que los datos no prueban.

### 8.2 Llevarlo a producción

Detalle de costes, gobierno del dato y plan de adopción en [`PRODUCCION_Y_COSTES.md`](PRODUCCION_Y_COSTES.md).

- **Ejecución diaria.** `vigia hoy --fecha AAAA-MM-DD` analiza un día con el histórico disponible a su cierre. La
  detección completa con el modelo tardó algo más de 3 minutos en la ejecución [E]. El notebook pasó el validador en
  local con `dbutils` simulado y produjo un CSV idéntico al del CLI. La ejecución en Databricks sigue sin verificar.
  [PR #93](https://github.com/cmartinezmeco/Restaurant-Brands-Europe/pull/93).
- **Solo pasado en todo.** Fijar `reto.ventana_escala` para que la variabilidad se mida con días anteriores, y
  entrenar el modelo solo con el pasado (como en la validación temporal), no con bloques futuros.
- **Calendario vivo.** Festivos locales, fiestas patronales, campañas, obras y aperturas de la competencia.
- **Seguimiento.** Alertas por día y canal, y porcentaje marcado como útil. Si el volumen se dispara, suele ser un
  problema de datos o de calendario.
- **Fuera de alcance** del prototipo: integración con los sistemas de RBE, despliegue en la nube y decisiones
  automáticas.

### 8.3 Cómo aportaría más el modelo con etiquetas de negocio

Hoy el modelo aprende de la regla, así que no puede saber más que ella. Con etiquetas de la empresa aprendería lo que
la regla no ve.

| | Etiquetas de nuestra regla (hoy) | Etiquetas de RBE (con las valoraciones de la web) |
|---|---|---|
| De dónde salen | Una fórmula fija | Personas que revisan cada caso y saben qué pasó |
| Qué aprende el modelo | A reproducir la fórmula | Los patrones de las incidencias reales, aunque no sigan ninguna fórmula |
| Techo | La propia regla (ya la imita: F1 1,000 [V]) | Ninguno fijado: puede corregir a la regla donde se equivoca |
| Qué mide la precisión | Acuerdo con la regla | Acierto frente a lo que pasó de verdad |

Por ejemplo, una caída moderada en un autoking de autopista que suele ser una avería, o una subida fuerte que siempre
resulta ser una promoción local. Cómo se pondría en marcha:

1. **Recoger etiquetas:** cada alerta revisada se marca como *sí era* o *falsa alarma* (la web ya guarda las
   valoraciones).
2. **Reentrenar** con esas etiquetas además de las de la regla.
3. **Revisar primero los casos en que el modelo duda** (probabilidad de 0,3 a 0,7): son los que más enseñan con menos
   trabajo.
4. **Medir frente a lo real** y ajustar los umbrales por canal o por tipo de local según el coste de cada error.
5. **Repetir cada mes.** La regla se queda como red de seguridad y para explicar.

---

## 9. Cómo reproducirlo

Copia `ventas_diarias.csv`, `restaurantes.csv`, `calendario.csv` y `validar_entrega.py` a `data/rbe/`. Git ignora esa
carpeta y las salidas locales. El [README](../README.md#reproducir-desde-cero) explica la preparación del entorno.

```bash
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
python scripts/reproducir.py               # comprobación inicial, detección, validador oficial y pruebas
vigia -c config/rbe.yaml evaluar           # validación temporal y sensibilidad → outputs/evaluacion.txt
vigia -c config/rbe.yaml banco --semilla 7 # banco de pruebas → outputs/rbe/banco.json
vigia -c config/rbe.yaml calibrar          # calibración de umbrales → outputs/rbe/
python scripts/revisar_alertas.py -c config/rbe.yaml   # revisión del top 100 → outputs/rbe/
vigia -c config/rbe.yaml tipos --banco --semilla 7     # banco de tipos → outputs/rbe/banco_tipos.json
vigia -c config/rbe.yaml tipos --ventaja --semilla 7   # cuánto antes avisa → outputs/rbe/ventaja.json
pytest -q                                  # tests/test_datos_rbe.py comprueba los recuentos de la carga
```

- Tiempos de esta ejecución, en un portátil con Windows 11: `detectar` 187 s, `evaluar` 125 s, `banco` 20 s, la
  revisión 3 s, el banco de tipos 81 s y la ventaja 88 s.
- El banco usa la semilla 7: misma semilla, mismo resultado. Dos ejecuciones de `vigia detectar` dan el mismo
  `anomalias.csv` byte a byte.
- Antes de subir nada, `python scripts/comprobar_datos.py` revisa que lo preparado para commit no lleve datos ni
  salidas reales.

**Qué lleva `anomalias.csv`.** Las columnas del reto (`restaurante_id`, `canal`, `fecha`, `tipo`, `score`) y, para
negocio: `magnitud` (la métrica que más se desvía: ventas o tickets), `desviacion_pct`, `ventas` y `ventas_referencia`,
`tickets` y `tickets_referencia`, `impacto_estimado_eur` (real − esperado), `z_ventas` y `z_tickets` (desviación en
unidades de variabilidad propia), `probabilidad`, `cumple_definicion`, el contexto previo y de la red, la palanca y la
explicación, la recomendación y el detalle. `avisos_red.csv` lleva un aviso por día compartido (fecha, ámbito, sentido
y cuántos locales se movieron).

---

## Anexo A: ejecuciones de las que salen las cifras

Todas sobre el código `e3cf5ca` (`main` tras #127), el 26/11/2026, en un portátil con Windows 11 y Python 3.11. La
huella sha256 de `anomalias.csv` empieza por `b9966b28c67a5ab8`.

| Marca | Comando | Notas |
|---|---|---|
| [D] | `pytest tests/test_datos_rbe.py` | 9 pruebas, pasan |
| [E] | `vigia -c config/rbe.yaml detectar` y `validar_entrega.py` | «ENTREGA VÁLIDA: 6010 alerta(s)» |
| [R] | Recuentos agregados sobre la carga y el `anomalias.csv` de [E] | Solo totales |
| [V] | `vigia -c config/rbe.yaml evaluar` | Validación temporal, hiperparámetros y sensibilidad |
| [B] | `vigia -c config/rbe.yaml banco --semilla 7` | |
| [T] | `python scripts/revisar_alertas.py -c config/rbe.yaml` sobre [E] | Con el arreglo del script para los nombres de columna de la entrega |
| [Z] | `vigia -c config/rbe.yaml tipos --banco --semilla 7` | |
| [W] | `vigia -c config/rbe.yaml tipos --ventaja --semilla 7` sobre [E] | |
| [C] | `vigia -c config/rbe.yaml calibrar` | En [`CALIBRACION.md`](CALIBRACION.md) |

Si cambia la definición, el modelo o los umbrales, todas estas cifras hay que volver a sacarlas con los comandos del
apartado 9.

---

## Anexo B: antecedente, el prototipo con datos sintéticos

Antes de tener los datos del reto, Vigía se construyó sobre un conjunto sintético generado por el propio proyecto
(`vigia generar`). Sirvió para montar el pipeline, la priorización, las explicaciones y la web. Sus mediciones no se
recogen aquí: el generador y el detector compartían supuestos y no dicen nada de los datos de RBE.

- **Método:** un patrón esperado en tres capas (lo habitual del local, el calendario y los restaurantes comparables),
  una rareza robusta y detección por episodios (días atípicos, cambios de nivel y de tendencia, vueltas a nivel y
  movimientos de mercado), con un Isolation Forest para la confianza.
- **Qué se quedó:** la priorización (adaptada a alertas diarias), las explicaciones, el control de cifras de la IA y la
  web. Los cambios de nivel y de tendencia volvieron como capa aparte para negocio (apartado 2.5), sin tocar la
  entrega. La detección por episodios se cambió por la definición del apartado 2, porque la entrega se cuenta por
  restaurante · canal · día.
