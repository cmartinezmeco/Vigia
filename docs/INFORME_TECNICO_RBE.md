# Informe técnico · Vigía con los datos de RBE

Método, supuestos, métricas, limitaciones, paso a producción y controles contra falsos positivos del detector que
genera `anomalias.csv` con los datos del reto (Burger King España, 541 restaurantes, sala, domicilio y autoking).
Este documento recoge también el modelo descrito en [`MODELO.md`](MODELO.md).

> **De dónde sale cada cifra.** Toda cifra lleva entre corchetes la ejecución de la que sale. Las ejecuciones están
> en el [anexo](#anexo-ejecuciones-de-las-que-salen-las-cifras). Aquí solo hay recuentos agregados: ninguna fila
> de los datos de RBE, ningún identificador de restaurante y ningún importe de un local concreto. Los ejemplos son
> inventados.

## En resumen

- **Unidad:** restaurante · canal · día, del 05/08/2023 al 30/09/2026. Julio de 2023 solo sirve de histórico.
- **Qué es una anomalía:** una regla explícita (la *definición*). Un día es anomalía si el cambio frente a lo
  esperado es grande en euros o tickets, es extremo para ese local y canal, el calendario no lo explica y no le pasa
  a la vez a buena parte de su comunidad o de España.
- **Quién decide las alertas:** un XGBoost que aprende esa definición a partir del contexto del día. Su probabilidad
  es el `score` de la entrega.
- **Resultado de la entrega:** 6.244 alertas en 3,2 años (3.537 caídas y 2.707 subidas) en 510 de los 541
  restaurantes: unas 5,4 al día en toda la red. Además, 18 avisos de día compartido [E].
- **Tres formas de medir, que no son intercambiables:** el modelo frente a la definición (validación temporal), la
  definición frente a anomalías que inyectamos nosotros (banco de pruebas) y una revisión de las 100 primeras
  alertas con referencias que el detector no usa. No hay etiquetas reales: **ninguna de las tres es un F1 frente a
  anomalías confirmadas por RBE**.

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
| Lo esperado de cada día | Las 8 semanas anteriores al día (solo pasado) | Ventas y tickets reales de días no excluidos |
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
| Canal pequeño | Esperado < 150 € o < 25 tickets | 201.359 |
| **Excluidos (al menos un motivo)** | | **230.301** |
| **Se evalúan** | | **1.110.475** |

Aparte, los **días compartidos** no se excluyen de antemano: se detectan después (apartado 2.1, condición 4) y salen
como aviso de red en lugar de como alerta de cada local. En esta ejecución hay 18 [E].

---

## 2. Método

```
datos ─► lo esperado (8 semanas × evolución de la cadena) ─► definición: 4 condiciones ─► etiquetas
                                                                                             │
     contexto del día (desviaciones, local, cadena, comunidad, calendario) ─► XGBoost ◄──────┘
                                                                                │
                                         anomalias.csv  (score = probabilidad × 100) ─► prioridad, explicación, web
```

### 2.1 La definición (la regla)

Un restaurante · canal · día es anomalía si cumple **las cuatro condiciones a la vez**:

| # | Condición | Parámetro |
|---|---|---|
| 1 | Cambio **material** frente a lo esperado, en ventas o en tickets | \|log(real / esperado)\| > **0,5**: por debajo del 61 % o por encima del 165 % de lo esperado |
| 2 | Cambio **extremo para ese local y canal** | más de **4 veces** su variabilidad habitual |
| 3 | El día **no está explicado** | apartado 1.2 |
| 4 | **No es un día compartido** | no se desvía a la vez el **20 %** de los locales de su comunidad ni el **4 %** de España (mínimo 8 locales) |

- **Lo esperado** = mediana del mismo día de la semana en las **8 semanas anteriores** (mínimo 5 con dato) ×
  **evolución de la cadena** ese día y en ese canal (mediana de real / esperado en todos los locales con ese canal).
  Solo usa el pasado y no usa días excluidos. La evolución de la cadena recoge campañas, festivos nacionales y la
  tendencia común.
- **Variabilidad habitual** = rango intercuartílico de la desviación logarítmica de la serie en días normales,
  dividido entre 1,349. Es robusta a los propios atípicos.
- Se miran **ventas y tickets**: la alerta lleva la métrica que más se desvía y el tipo (`caida` o `subida`) sale de
  su signo. Trabajar en logaritmos hace simétricas las subidas y las caídas.

**Ejemplo inventado.** Un martes normal, el domicilio de un local espera 1.000 € y 80 tickets y vende 450 € con 35
tickets. En ventas, real / esperado = 0,45: log(0,45) = −0,80, fuera de la banda (condición 1). Si su variabilidad
habitual es 0,12 en logaritmo (un ±12 %), la desviación son 6,7 veces su variabilidad (condición 2). Es alerta si
ese martes no es festivo ni víspera en su provincia (3) y si no cae a la vez una parte grande de su comunidad (4).

Código: `reto.referencia_historica` y `reto.alertas_historicas`. Umbrales: bloque `reto` de `config/rbe.yaml`.

### 2.2 El modelo de la entrega (XGBoost)

**Por qué un modelo encima de la regla.** La regla es trazable pero dura: un día al 4,1 de rareza entra y uno al 3,9
no. El modelo aprende la definición a partir del contexto de cada día y da una probabilidad continua, útil para
ordenar. Es también la pieza que se reentrena cuando Operaciones marque alertas como «sí era» o «falsa alarma».

| | |
|---|---|
| Qué predice | Probabilidad de que un restaurante · canal · día sea anomalía según la definición |
| Filas | Cada día con ventas no excluido: 1.110.475 [E] |
| Etiquetas | Las de la definición: 6.079 anomalías [E] |
| Variables | Desviación de ventas y tickets frente al último mes y a los dos últimos meses (en % y en unidades de variabilidad propia); variabilidad habitual, nivel de venta esperado, desviación del día anterior y de los otros canales del local; evolución de la cadena en ventas y tickets; número y proporción de locales de la comunidad y de España que suben o bajan ese día; canal, día de la semana y mes |
| Configuración | `XGBClassifier`, 300 árboles, profundidad 6, tasa de aprendizaje 0,08, submuestreo 0,8; el canal como categoría |
| Entrenamiento de la entrega | Validación cruzada por bloques de 4 semanas repartidos en 4 grupos: cada día lo decide un modelo que no ha visto su bloque |
| Alerta | Probabilidad ≥ 0,5; `score` = probabilidad × 100 |

Código: `clasificador.py`.

**Ojo con lo que significa.** El modelo no descubre anomalías que la definición no conozca: imita la definición
suavizando su borde. De las 6.244 alertas de la entrega, 6.037 cumplen también la definición [E]. Las otras 207 no
cumplen alguna de sus condiciones, aunque son muy raras para su local (una mediana de 5,7 veces su variabilidad) [R]:
el modelo no copia la regla al pie de la letra, y esas alertas son las primeras que conviene revisar a mano.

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
comunidad entera desviada 3 semanas seguidas). `anomalias.csv` sale idéntico byte a byte con y sin esta capa [Y].

Con cambios inyectados en series reales [Z]: se detecta el 59,2 % de los escalones (aviso a los 15 días, mediana) y
el 37,5 % de las rampas (38 días), y 5 de 6 movimientos de zona (20 días). En los datos sin tocar da 0,68 cambios por
serie y año. En los datos del reto [Y]: 1.109 cambios de nivel, 431 de tendencia y 18 movimientos de zona; el último
día siguen abiertos 15, 15 y 0.

**Cuánto antes avisa** [W]. Frente a una revisión semanal con el mismo número de avisos (±27,5 % dos semanas seguidas,
con el mismo «lo habitual»), Vigía avisa antes en el 63,7 % de los cambios de nivel y el 70,5 % de los de tendencia,
una mediana de 3 y 5 días; si la revisión exige tres semanas (±20 %), de 6 y 9 días. Una revisión semanal laxa
(±10 %, dos semanas) avisa antes que Vigía, pero con 6,5 veces más avisos. Detalle en
[`TIPOS_ALERTA.md`](TIPOS_ALERTA.md).

---

## 3. Cómo se fijaron los parámetros

| Parámetro | Valor | Justificación |
|---|---|---|
| Ventana de lo esperado | 8 semanas | Estable y a la vez corta para seguir los cambios de nivel del local |
| Banda de materialidad | ±0,5 en log | Un día normal se aparta de lo esperado una mediana del 12,7 %, y el 90 % de los días menos del 34,8 % [V]. ±0,5 queda claramente fuera de ese ruido y garantiza que toda alerta sea al menos un −40 % o un +65 % |
| Umbral de variabilidad | ×4 | Codo del análisis de sensibilidad |
| Días compartidos | 20 % de la comunidad / 4 % de España, mínimo 8 | Proporciones, para que valgan igual en comunidades grandes y pequeñas |

**Análisis de sensibilidad** (`vigia evaluar`, sin etiquetas) [V]:

| Umbral de variabilidad (banda ±0,5) | ×3 | ×3,5 | **×4** | ×4,5 | ×5 | ×5,5 |
|---|---:|---:|---:|---:|---:|---:|
| Alertas de la definición | 10.777 | 8.925 | **6.079** | 3.878 | 2.765 | 2.010 |
| Candidatos que caen en días compartidos | 43,3 % | 19,9 % | **10,0 %** | 11,5 % | 11,1 % | 10,5 % |
| Un día normal lo supera… | 1 de 51 | 1 de 96 | **1 de 164** | 1 de 253 | 1 de 357 | 1 de 495 |
| …y por puro azar (normal) | 1 de 185 | 1 de 1.075 | **1 de 7.894** | 1 de 73.580 | — | — |

- Por debajo de ×4, gran parte de lo que salta son movimientos de toda una zona: ruido, no problemas del local. A
  partir de ×4 esa proporción se estabiliza en torno al 10 %.
- Las ventas tienen colas mucho más gruesas que una normal: ×4 se supera 48 veces más a menudo de lo que daría el
  azar. Por eso un umbral estadístico no basta solo: hacen falta también la banda y el filtro de días compartidos.

| Banda (umbral ×4) | ±0,3 | ±0,4 | **±0,5** | ±0,6 | ±0,7 |
|---|---:|---:|---:|---:|---:|
| Alertas de la definición | 6.105 | 6.105 | **6.079** | 5.817 | 5.201 |

±0,5 es el valor más exigente que casi no quita alertas que ya son extremas para el local (26 de 6.105).

### 3.1 Calibración con anomalías inyectadas

`vigia calibrar` prueba combinaciones de rareza, banda, día compartido y ventana con el banco de pruebas, con
validación temporal (ajuste hasta el 31/03/2026, validación de abril a agosto de 2026, otras semillas, septiembre sin
leer) y una regla de elección fijada antes de ejecutar. Detalle en [`CALIBRACION.md`](CALIBRACION.md).

Resultado de la ejecución del 25/11/2026 [C]: la regla proponía ser más estrictos (rareza 4,5, día compartido 10 % y
2 %), con F1 del banco en validación de 0,239 a 0,264 y recall de 0,451 a 0,365. **No se aplicó**: el banco cuenta
como fallo cada anomalía real sin etiquetar que el detector encuentra, así que premia avisar poco. La configuración
de la entrega es la de la tabla anterior.

Hay una segunda versión de la calibración en curso (#33) que puntúa cada combinación con varios supuestos sobre
cuántas de esas alertas previas son buenas. Si cambia la configuración, todas las cifras de este informe marcadas
[E], [R], [V], [B] y [T] hay que volver a sacarlas con los comandos del apartado 9.

---

## 4. Resultados

Tres referencias distintas. Cada una responde a una pregunta diferente y ninguna mide el acierto frente a anomalías
confirmadas.

| | Qué mide | Referencia | Periodo y datos |
|---|---|---|---|
| 4.1 Validación temporal | Si el modelo aplica la definición en datos que no ha visto | Etiquetas de la definición | Entrena hasta 30/09/2025; test 01/10/2025–30/09/2026; datos reales |
| 4.2 Banco de pruebas | Si la definición encuentra anomalías conocidas y evita trampas | 600 anomalías inyectadas | 05/08/2023–30/09/2026; datos reales con inyecciones |
| 4.3 Revisión del top 100 | Si las primeras alertas de la entrega tienen sentido | Referencias independientes del detector | Las 100 primeras de la entrega |

### 4.1 El modelo frente a la definición

Partición temporal: el modelo se entrena con 740.153 días hasta el 30/09/2025 (4.131 anomalías según la definición) y
se mide en el último año, del 01/10/2025 al 30/09/2026, que no ve nunca: 370.322 días y 1.948 anomalías.

| | F1 | Precisión | Recall | precision@100 | Alertas |
|---|---:|---:|---:|---:|---:|
| **Sistema actual (XGBoost + filtro de eventos generales)** | **0,993** | **1,000** | 0,987 | 1,00 | — |
| XGBoost antes del filtro (probabilidad ≥ 0,5) [V] | 0,965 | 0,945 | 0,987 | 1,00 | 2.035 |
| Regla sencilla (4 semanas, ±50 %) | 0,128 | 0,070 | 0,788 | — | — |

Para el sistema con filtro, el F1 por canal es 0,999 en autoking, 0,998 en domicilio y 0,988 en sala. Por tipo es 1,000 en caídas y 0,983 en subidas. La evaluación está descrita en [Modelo, test temporal](MODELO.md#51-test-temporal) y se incorporó con el [PR #121](https://github.com/cmartinezmeco/Restaurant-Brands-Europe/pull/121).

- Antes del filtro final [V], según el corte de probabilidad: entre 0,3 y 0,9, la precisión va de 0,94 a 0,96 y el
  recall de 0,99 a 0,97.
- Variables que más pesan: la desviación de tickets frente a los dos últimos meses en unidades de variabilidad
  propia (86,1 %), el indicador de cambio material y extremo (4,1 %), los locales de la comunidad que suben mucho ese
  día (1,7 %) y los de España que caen mucho (1,6 %).
- En la ejecución completa de la entrega, con validación cruzada por bloques, el modelo reproduce la definición fuera
  de muestra con F1 0,980 (precisión 0,967, recall 0,993) [E].

El F1 de 0,993 mide cuánto reproduce el sistema actual nuestra definición en el test temporal. Los apartados 4.2 y 4.3 aportan otras comprobaciones sobre anomalías inyectadas y la utilidad de las primeras alertas.

### 4.2 Banco de pruebas: anomalías inyectadas [B]

`vigia banco` mete en los datos reales 600 anomalías conocidas (caídas y subidas de tres tamaños, en ventas, en
tickets o en ambas, de 1 a 4 días, en días normales) y **trampas** que no deben dar alerta: una bajada compartida por
toda una comunidad, festivos de la provincia con ventas raras, canales muy pequeños y una deriva lenta. Mide con las
métricas del enunciado: acierto si coinciden restaurante, canal, día **y** tipo.

El banco evalúa la definición sobre anomalías inyectadas. Para el modelo y el sistema con filtro, véase el test temporal del apartado 4.1. La referencia del banco es la mediana del mismo día de la semana de las cuatro semanas anteriores, con un umbral fijo de ±50 %.

Semilla 7: 601 días con anomalía inyectada y 1.284 días trampa (224 de comunidad, 80 festivos, 80 de canal pequeño y
900 de deriva lenta).

| | F1 | Precisión | Recall | Recall en € | Precisión sin las alertas previas | precision@100 sin las alertas previas |
|---|---:|---:|---:|---:|---:|---:|
| **Definición de Vigía** | 0,073 | 0,040 | 0,423 | 0,551 | **0,798** | **0,94** |
| Regla sencilla | 0,005 | 0,002 | 0,507 | 0,609 | 0,003 | 0,00 |

| Trampas con alerta | Comunidad | Festivo | Canal pequeño | Deriva lenta |
|---|---:|---:|---:|---:|
| **Definición de Vigía** | **15 / 224** | **0 / 80** | **0 / 80** | **3 / 900** |
| Regla sencilla | 149 / 224 | 59 / 80 | 79 / 80 | 62 / 900 |

| Recall de la definición por tamaño | Pequeña (−28 a −40 % o ×1,4–1,6) | Media | Grande (−58 a −80 % o ×2,1–3) |
|---|---:|---:|---:|
| | 0,08 | 0,42 | 0,80 |

**Cómo leerlo.**

- **La precisión y el F1 del banco no son la precisión del detector.** Los datos ya traen anomalías reales sin
  etiquetar: el detector encuentra unas 6.000 y el banco solo conoce las 601 que metimos, así que cuenta las demás
  como fallos. Por la misma razón el precision@100 es 0: las 100 primeras son anomalías reales grandes, no las
  inyectadas. Quitando las alertas que ya salían en los datos sin tocar, la precisión es 0,798 y el precision@100,
  0,94.
- **Las anomalías pequeñas no se alertan a propósito.** Casi todas quedan dentro de la banda de ±0,5: la definición
  decide que un −30 % en un día no merece por sí solo una alerta.
- **La diferencia con la regla sencilla está en las trampas:** la regla salta en dos de cada tres días compartidos y
  en casi todos los festivos y canales pequeños. Vigía, en 18 de 1.284 trampas.
- Recall por canal: sala 0,44, autoking 0,44, domicilio 0,38. Caídas y subidas, 0,42 y 0,43.

### 4.3 Revisión de las 100 primeras alertas [T]

Cada alerta del top 100 se contrasta con referencias que el detector no usa: la mediana de las 8 semanas previas sin
días especiales, los otros canales del local, los días contiguos, la misma fecha de años anteriores, el calendario
provincial y el volumen del canal. Detalle en [`REVISION_ALERTAS.md`](REVISION_ALERTAS.md).

| Clasificación | Sala | Domicilio | Autoking | Total |
|---|---:|---:|---:|---:|
| Clara: la referencia independiente confirma la desviación y no se repite en años anteriores | 38 | 32 | 17 | **87** |
| Dudosa | 2 | 7 | 1 | **10** |
| Posible problema de registro | 1 | 2 | 0 | **3** |
| Explicada por calendario, día compartido o canal pequeño | 0 | 0 | 0 | **0** |

- La referencia independiente confirma la desviación en 99 de las 100.
- Ninguna cae en día compartido, calendario ni canal pequeño: los filtros funcionan en la cabeza del ranking.
- «Clara» quiere decir que la desviación se sostiene frente a referencias independientes, no que se conozca la causa
  ni que esté confirmada en tienda. **No es una estimación del precision@100 frente a etiquetas reales.**
- La revisión a mano de una muestra de 20 alertas (12 completadas: 8 claras y 4 dudosas) está documentada como
  preliminar en [`REVISION_ALERTAS.md`](REVISION_ALERTAS.md). La segunda revisión y el acuerdo sobre las cuatro alertas en común siguen sin evidencia registrada. El [PR #86](https://github.com/cmartinezmeco/Restaurant-Brands-Europe/pull/86) cerró la tarea con la clasificación mediante el script.

---

## 5. Variantes probadas y descartadas

| Variante | Qué pasó | Decisión |
|---|---|---|
| Detector por episodios del prototipo sintético (patrón esperado en 3 capas, CUSUM para cambios de nivel y tendencia, mercado, Isolation Forest) | La entrega es por día y el F1 del enunciado se cuenta por restaurante · canal · día | Se apagan los cambios de nivel, tendencia, recuperaciones y mercado (`deteccion.tipos_activos: [puntual]`); el código se conserva |
| Rellenar con 0 los días sin fila | Cada hueco era una falsa caída | Un día sin fila no se evalúa |
| Lo esperado con vecinos de ±6 semanas (antes y después) y XGBoost como previsión de la venta | Usaba el futuro del propio día y mezclaba previsión con detección | Lo esperado usa solo el pasado; XGBoost pasa a clasificar |
| Regla sencilla (4 semanas, ±50 %) | Frente a la definición, F1 0,128 [V]; en el banco salta en 149 de 224 días compartidos y en 59 de 80 festivos [B] | Solo como referencia |
| Umbral de variabilidad ×3 o ×3,5 | Gran parte de lo que salta son movimientos de toda una zona | ×4, en el codo |
| Umbrales más estrictos que propone la primera calibración | El banco premia avisar poco; el recall baja de 0,451 a 0,365 [C] | No se aplica (apartado 3.1) |
| Banda de ±0,3 o ±0,4 | Las mismas 6.105 alertas en los dos casos; con ±0,5, 26 menos [V] | ±0,5: cada alerta es al menos un −40 % o un +65 % |

---

## 6. Controles contra falsos positivos

1. **Calendario por provincia** descontado antes de medir: festivos, vísperas, fechas especiales y fechas fijas.
2. **Ciclo de vida del local**: aperturas, altas de canal, cierres, bajas y reformas no se evalúan.
3. **Canales pequeños** fuera: por debajo de 150 € o 25 tickets esperados, un día raro es ruido.
4. **Doble condición**: el cambio tiene que ser grande en sí (banda) **y** extremo para ese local (variabilidad).
   Ninguna de las dos basta sola: un ±13 % puede ser extremo en un local muy estable, y un −45 % puede ser normal en
   un domicilio muy ruidoso.
5. **Evolución de la cadena** en lo esperado: una campaña nacional o un partido mueven lo esperado de todos.
6. **Días compartidos**: si se desvía a la vez buena parte de una comunidad o de España, sale un aviso de red, no una
   alerta por local (18 en la entrega [E]).
7. **Un día sin fila no es cero.**
8. **Variabilidad propia robusta** (rango intercuartílico): los atípicos de la serie no inflan su propia escala.
9. **Prioridad** para Operaciones: lo pequeño y aislado cae abajo.

**Qué errores pueden seguir apareciendo:**

- **Eventos locales sin calendario** (fiestas patronales, obras, un partido en la ciudad): en la revisión del top 100,
  9 alertas coinciden con la misma fecha de años anteriores [T].
- **Cierres o aperturas parciales del local**: todos los canales caen a la vez; en el top 100 pasa en 23 [T].
- **Registro incompleto**: días con 1 o 2 tickets junto a un día sin registro; 3 de las 100 primeras [T].
- **Varias alertas del mismo episodio**: la entrega es por día; las 100 primeras son 86 episodios [T]. La web las
  agrupa.
- **Cambios lentos**: una deriva de semanas entra poco a poco en lo esperado y no se alerta. Es una limitación, no un
  control.

---

## 7. Limitaciones

1. **No hay etiquetas reales.** Las tres medidas del apartado 4 son aproximaciones: el modelo frente a nuestra propia
   definición, la definición frente a anomalías inventadas y una revisión con reglas. No estiman el F1 ni el
   precision@100 que daría una evaluación con etiquetas de RBE.
2. **La precisión del banco está sesgada a la baja.** Las anomalías reales sin etiquetar que el detector encuentra
   cuentan como fallos. Por eso se da también la precisión sin contar las alertas que ya salían en los datos sin
   tocar.
3. **Importes escalados por restaurante.** El impacto en euros compara un local consigo mismo. Entre locales hay que
   mirar también la desviación en porcentaje. La prioridad usa euros y por eso puede favorecer a los locales con
   escala mayor.
4. **11 locales sin ficha de maestro.** Sin provincia ni comunidad: usan un calendario nacional de respaldo, así que
   sus festivos autonómicos y locales no se descuentan, y para los días compartidos se agrupan entre ellos en lugar
   de con su comunidad real.
5. **Festivos locales incompletos.** El calendario trae festivos por provincia, no por municipio, ni fiestas
   patronales, ferias o eventos deportivos.
6. **Sin causas.** Una alerta dice qué se ha desviado, cuánto y qué revisar. No puede decir por qué: eso lo confirma
   Operaciones.
7. **Grano diario.** Ni tramo horario ni producto: una caída solo en cenas o por falta de stock de un producto se ve
   diluida en el día.
8. **Empates en la cabeza del ranking.** 249 alertas tienen un `score` igual o mayor que el del puesto 100 (el
   modelo satura en 99,99) [R]; quién entra en las 100 primeras lo decide el desempate.
9. **Cambios de tendencia lentos.** La entrega es diaria y su detector no los busca. Los busca la capa de tipos
   (apartado 2.5), pero las rampas pequeñas se le escapan: detecta el 37,5 % de las inyectadas y avisa a las 5
   semanas, mediana [Z]. Sin un año previo no se evalúan.
10. **Variabilidad medida con todo el periodo.** Es una decisión para un análisis retrospectivo; en producción debe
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
  detección completa con el modelo tardó un minuto y medio en la ejecución [E]. El notebook pasó el validador en local con `dbutils` simulado y produjo un CSV idéntico al del CLI. La ejecución en Databricks sigue sin verificar. [PR #93](https://github.com/cmartinezmeco/Restaurant-Brands-Europe/pull/93)
- **Solo pasado en todo.** Fijar `reto.ventana_escala` para que la variabilidad se mida con días anteriores, y
  entrenar el modelo solo con el pasado (como en la validación temporal), no con bloques futuros.
- **Retroalimentación.** Que Operaciones marque cada alerta como útil o no (la web ya guarda las valoraciones). Con
  esas etiquetas, el modelo deja de imitar la regla y aprende lo que le sirve a negocio, y los umbrales se
  recalibran por canal.
- **Calendario vivo.** Festivos locales, fiestas patronales, campañas, obras y aperturas de la competencia.
- **Seguimiento.** Alertas por día y canal, y porcentaje marcado como útil. Si el volumen se dispara, suele ser un
  problema de datos o de calendario.
- **Fuera de alcance** del prototipo: integración con los sistemas de RBE, despliegue en la nube y decisiones
  automáticas.

---

## 9. Cómo reproducirlo

Copia `ventas_diarias.csv`, `restaurantes.csv`, `calendario.csv` y `validar_entrega.py` a `data/rbe/`. Git ignora esa carpeta y las salidas locales. El [README](../README.md#reproducir-desde-cero) explica la preparación del entorno.

```bash
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
python scripts/reproducir.py               # comprobación inicial, detección, validador oficial y pruebas
vigia -c config/rbe.yaml evaluar           # validación temporal y sensibilidad → outputs/evaluacion.txt
vigia -c config/rbe.yaml banco --semilla 7 # banco de pruebas → outputs/rbe/banco.json
vigia -c config/rbe.yaml calibrar          # calibración de umbrales → outputs/rbe/
python scripts/revisar_alertas.py -c config/rbe.yaml   # revisión del top 100 → outputs/rbe/
pytest -q                                  # tests/test_datos_rbe.py comprueba los recuentos de la carga
```

- Tiempos en un portátil: `detectar` 93 s, `evaluar` 40 s, `banco` 14 s y la revisión 3 s. `calibrar`, unos 5 minutos.
- El banco usa la semilla 7: misma semilla, mismo resultado.
- Antes de subir nada, `python scripts/comprobar_datos.py` revisa que lo preparado para commit no lleve datos ni
  salidas reales.

---

## Anexo: ejecuciones de las que salen las cifras

| Marca | Comando | Código | Fecha |
|---|---|---|---|
| [D] | `pytest tests/test_datos_rbe.py` (9 pruebas, pasan) y recuento [R] | `5ca05f2` | 26/11/2026 |
| [E] | `vigia -c config/rbe.yaml detectar` | `5ca05f2` | 26/11/2026 |
| [R] | Recuentos agregados sobre la carga y `anomalias.csv` de [E] | `5ca05f2` | 26/11/2026 |
| [V] | `vigia -c config/rbe.yaml evaluar` | `5ca05f2` | 26/11/2026 |
| [B] | `vigia -c config/rbe.yaml banco --semilla 7` | `5ca05f2` | 26/11/2026 |
| [C] | `vigia calibrar` | ver [`CALIBRACION.md`](CALIBRACION.md) | 25/11/2026 |
| [T] | `python scripts/revisar_alertas.py -c config/rbe.yaml` sobre [E] | `5ca05f2` | 26/11/2026 |
| [Y] | `vigia detectar` (tipos en `outputs/tipos_alerta.csv`) | rama `feat/ventaja-aviso` | 26/11/2026 |
| [Z] | `vigia tipos --banco --semilla 7` | rama `feat/ventaja-aviso` | 26/11/2026 |
| [W] | `vigia tipos --ventaja --semilla 7` sobre [Y] | rama `feat/ventaja-aviso` | 26/11/2026 |
