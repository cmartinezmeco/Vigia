# Modelo de detección de anomalías

Cómo decide Vigía si un restaurante · canal · día es una anomalía: qué hace cada parte, cómo se entrena y valida el
modelo, qué aporta y cómo aportaría más con etiquetas de negocio.

## Resumen

- **Una regla define qué es una anomalía**: un cambio grande, raro para ese local, en un día sin explicación y que
  no afecta a toda la zona.
- **XGBoost aprende esa definición** y da a cada día una **confianza** (probabilidad de 0 a 1) de que sea anomalía.
  Decide las alertas y su orden.
- **Los eventos generales** (se mueve media zona a la vez) se apartan al final como avisos de red.
- Sin etiquetas de RBE, el modelo solo puede imitar la regla; con etiquetas de negocio aprendería lo que la regla no
  sabe (apartado 7).

**Qué se mide, cuándo y contra qué** (datos del 01/07/2023 al 30/09/2026):

| Medida | Datos con los que se mide | Contra qué se compara | Resultado |
|---|---|---|---|
| Test temporal del sistema | entrena 07/2023–09/2025 · test **10/2025–09/2026** | etiquetas de nuestra regla | F1 **1,000** · precisión 1,000 · recall 1,000 · precision@100 1,00 |
| Mismo test sin el filtro final | igual | etiquetas de nuestra regla | F1 0,960 · precisión 0,923 · recall 1,000 |
| Regla sencilla del README | test 10/2025–09/2026 | etiquetas de nuestra regla | F1 0,149 · precisión 0,082 · recall 0,811 |
| Búsqueda de hiperparámetros | entrena hasta 09/2024 · elige con **10/2024–09/2025** · test **10/2025–09/2026** | etiquetas de nuestra regla | 8 configuraciones entre 0,999 y 1,000 en validación; en test, 1,000 |
| Análisis de sensibilidad de los umbrales | todo el periodo | nada (no usa etiquetas): cuenta alertas y días de evento general | codo en ×4; entre ±25 % y ±35 % no cambia ninguna alerta |

**Qué significa cada métrica**:
- **Precisión**: de las alertas que da el modelo, cuántas son anomalía según la definición.
- **Recall**: de las anomalías que hay según la definición, cuántas encuentra el modelo.
- **F1**: media armónica de las dos; solo es alta si ambas lo son.
- **precision@100**: precisión en las 100 alertas con más confianza, que son las que negocio miraría primero.

Todas comparan el modelo con nuestra definición: miden lo bien que la aprende y la aplica en datos que no vio, no el
acierto frente a incidencias reales, que no tenemos etiquetadas.

## 1. Cómo encaja cada parte

Cuatro pasos, siempre en este orden:

| Paso | Qué hace | Quién |
|---|---|---|
| **1. Quitar los días explicados** | Festivos, vísperas, Navidad y Reyes, aperturas, cierres, reformas y canales pequeños. **Desaparecen**: ni la regla ni el modelo los miran. | Reglas del README del reto |
| **2. Etiquetar** | En los días que quedan, la regla marca cuáles son anomalía. Son las etiquetas con las que aprende el modelo. | La regla (nuestra definición) |
| **3. Decidir** | XGBoost da a cada día su probabilidad de anomalía. **Decide las alertas** (probabilidad ≥ 0,5) y su orden (`score`). | El modelo |
| **4. Separar los eventos generales** | Si ese día se mueve a la vez buena parte de la comunidad o de España, no es una alerta de cada local, sino **un aviso de red** (`avisos_red.csv`). | Regla de negocio |

El paso 4 se aplica también a la salida del modelo porque los modelos de árboles no extrapolan a eventos mayores que
los que vieron al entrenar (ver 5.3).

## 2. Qué es una anomalía (la regla)

Un día es anomalía si cumple **las cuatro condiciones**:

| # | Condición | Parámetro |
|---|---|---|
| 1 | Cambio **material** frente a lo esperado, en ventas o tickets | al menos un **30 %**: por debajo del 70 % o por encima del 130 % de lo esperado |
| 2 | Cambio **extremo para ese local y canal** | más de **4 veces** su variabilidad habitual |
| 3 | El día **no está explicado** | paso 1 |
| 4 | **No es un evento general** | no se mueve a la vez el **25 %** de los locales de su comunidad ni el **5 %** de España (mínimo 8 locales) |

- **Lo esperado** = mediana del mismo día de la semana en las **4 semanas anteriores** (mínimo 3 con dato), como la
  referencia del enunciado, × **evolución de la cadena** ese día y canal (mediana de real / esperado en todos los
  locales). Solo usa el pasado.
- **Variabilidad habitual** = rango intercuartílico de la desviación logarítmica de la serie en días normales (÷ 1,349).
- **Tipo**: `caida` o `subida`, según el signo de la métrica que más se desvía.

**Días explicados** (README del reto): festivos, vísperas y fechas especiales de la provincia del local; 24, 25 y
31/12 y 1, 5 y 6/1; 8 semanas tras una apertura o alta de canal y 4 antes de un cierre o baja; ±7 días alrededor de
cierres de 7 días o más; canales pequeños (esperado < 150 € o < 25 tickets).

Código: `reto.referencia_historica` y `reto.alertas_historicas`. Umbrales: bloque `reto` de `config/rbe.yaml`.

## 3. Cómo se fijaron los umbrales

| Parámetro | Valor | Justificación |
|---|---|---|
| Ventana | 4 semanas (mínimo 3 con dato) | La del enunciado; se adapta rápido a los cambios de nivel de cada local |
| Banda | ±30 % | Suelo de materialidad, fácil de explicar a negocio: entre ±25 % y ±35 % no cambia ninguna alerta, porque quien filtra es la variabilidad |
| Variabilidad | ×4 | Codo del análisis de sensibilidad |
| Eventos generales | 25 % comunidad / 5 % España | Proporciones: valen igual en comunidades grandes y pequeñas |

**Análisis de sensibilidad** (`vigia evaluar`, todo el periodo, sin etiquetas). Para cada umbral se mira qué parte
de los días que saltarían son en realidad eventos generales (se mueve media zona a la vez): eso es ruido para el
objetivo, que es encontrar problemas de un local.

| Umbral de variabilidad | ×3 | ×3,5 | **×4** | ×4,5 | ×5 | ×5,5 |
|---|---|---|---|---|---|---|
| Alertas | 13.652 | 9.725 | **6.136** | 3.931 | 2.750 | 1.978 |
| Candidatos que son eventos generales | 37,5 % | 15,2 % | **9,1 %** | 9,0 % | 8,3 % | 8,7 % |

- **De ×3 a ×4, subir el umbral limpia ruido**: la parte de eventos generales cae del 37,5 % al 9,1 %.
- **A partir de ×4 ya no limpia nada** (se queda en torno al 9 %): solo se pierden alertas de locales.
- **×4 es el umbral más bajo en el que el ruido deja de bajar**: por debajo salta ruido; por encima solo se pierden
  alertas buenas.
- Las ventas tienen colas gruesas: en días normales ×4 se supera 1 de cada 161 días (por azar, 1 de cada 7.894). Por
  eso un umbral estadístico no basta: hacen falta la materialidad y el filtro de eventos generales.

| Banda | ±25 % | **±30 %** | ±35 % | ±40 % | ±45 % |
|---|---|---|---|---|---|
| Alertas | 6.136 | **6.136** | 6.135 | 6.108 | 6.081 |

La banda es un suelo de materialidad: entre ±25 % y ±35 % no cambia ninguna alerta, y a partir de ±40 % empieza a
quitar alertas extremas. ±30 % garantiza que toda alerta sea un cambio de al menos un 30 % y se explica fácil.

## 4. El modelo (XGBoost)

**Qué predice**: la probabilidad de que un restaurante · canal · día sea anomalía según la definición, es decir,
una **confianza** de 0 a 1. La regla solo dice sí o no; el modelo dice cuánto se parece cada día a una anomalía. Un
0,99 es una anomalía clara, y un 0,55 un caso al borde que conviene mirar con más cuidado.

**Filas**: cada día con ventas y sin explicación (≈1,1 millones).

| Grupo de variables | Variables |
|---|---|
| Desviación | cambio de ventas y tickets frente al último mes y a los dos últimos meses, en % y en unidades de variabilidad propia |
| Local | variabilidad habitual, nivel esperado, desviación del día anterior, desviación de sus otros canales |
| Cadena | evolución de la cadena ese día (ventas y tickets) |
| Zona | número y proporción de locales de la comunidad y de España que suben o bajan ese día |
| Calendario | canal, día de la semana, mes |

**Configuración**: `XGBClassifier`, 300 árboles, profundidad 6, tasa de aprendizaje 0,08, submuestreo 0,8, peso
mínimo por hoja 10. Elegida con la búsqueda del apartado 5.2.

**Para la entrega**: validación cruzada por bloques de 4 semanas en 4 grupos; cada día lo decide un modelo que no ha
visto su bloque. Alerta si probabilidad ≥ 0,5; `score` = probabilidad × 100.

**Variables más importantes**: desviación de tickets frente a las 4 semanas anteriores (87 %), cambio material y extremo
para el local (4 %), locales de la comunidad y de España que se mueven ese día (≈4 %).

Código: `clasificador.py`.

## 5. Validación

Datos: del **01/07/2023 al 30/09/2026**. Sin etiquetas reales, todas las métricas comparan el modelo con **nuestra
definición**: miden lo bien que la aprende y la aplica en datos que no ha visto, no el acierto frente a anomalías
reales. Todo se reproduce con `vigia evaluar` (`outputs/evaluacion.txt`).

Cómo se reparten los datos, siempre por fechas (nunca al azar, para no entrenar con el futuro):

| Prueba | Entrenamiento | Validación (elegir) | Test (medir) |
|---|---|---|---|
| Test temporal (5.1) | 07/2023 – 09/2025 | – | 10/2025 – 09/2026 |
| Hiperparámetros (5.2) | 07/2023 – 09/2024 | 10/2024 – 09/2025 | 10/2025 – 09/2026 |

El test solo se usa para medir al final, nunca para elegir nada.

### 5.1 Test temporal

- Entrenamiento: 01/07/2023 – 30/09/2025.
- Test: **01/10/2025 – 30/09/2026** (359.259 días, 2.048 anomalías según la definición). El modelo no lo ve nunca.

| | F1 | Precisión | Recall | precision@100 |
|---|---|---|---|---|
| **Sistema (XGBoost + paso 4)** | **1,000** | **1,000** | 1,000 | 1,00 |
| XGBoost sin el paso 4 | 0,960 | 0,923 | 1,000 | – |
| Regla sencilla del README (4 semanas, ±50 %) | 0,149 | 0,082 | 0,811 | – |

Por canal: autoking, domicilio y sala 1,000. Por tipo: caída 1,000 · subida 0,999. El resultado no cambia con el
umbral de probabilidad: entre 0,3 y 0,9, precisión 1,00 y recall de 1,00 a 0,99. Que salga tan alto es lo esperable:
el modelo aprende una definición calculada sobre los mismos datos (apartado 6).

### 5.2 Hiperparámetros

Tres tramos para no usar el test al elegir: entrenamiento hasta 09/2024, **elección con 10/2024 – 09/2025** y test el
último año.

| Configuración | F1 validación |
|---|---|
| **Actual** (prof. 6, 300 árboles, lr 0,08, hoja 10) | **0,999** |
| Simple (prof. 4, 200, lr 0,1, hoja 50) | 0,999 |
| Prof. 4, 500, lr 0,05, hoja 10 | 1,000 |
| Prof. 6, 200, lr 0,1, hoja 10 | 0,999 |
| Prof. 6, 500, lr 0,05, hoja 50 | 1,000 |
| Prof. 8, 300, lr 0,08, hoja 10 | 0,999 |
| Prof. 8, 500, lr 0,05, hoja 50 | 1,000 |
| Prof. 10, 300, lr 0,05, hoja 20 | 1,000 |

Las ocho configuraciones, de muy simples a muy complejas, quedan a menos de 0,001 entre sí, y en test la elegida y la
actual dan 1,000: el resultado no depende de los hiperparámetros. Se mantiene la actual.

### 5.3 Dónde se equivoca el modelo

Sin el paso 4, **todas** sus falsas alarmas (170 en el test) son días de evento general, y solo se deja 1 anomalía.
Los eventos más grandes, como el **apagón del 28/04/2025**, son mayores que cualquiera de los que el modelo vio al
entrenar y, como los árboles no extrapolan, los trata como cientos de anomalías sueltas. Por eso los eventos generales se separan con una regla y se presentan como avisos
de red.

## 6. Qué aporta el modelo (y qué no)

**Qué no aporta hoy**: un criterio distinto. Aprende de la regla, así que no puede saber más que ella; con el paso 4
sus alertas coinciden con la definición. `vigia detectar --sin-modelo` da prácticamente la misma lista.

**Qué sí aporta**:

| | Solo la regla | Con el modelo |
|---|---|---|
| Respuesta | sí / no | probabilidad: ordena las alertas y muestra los casos al borde del umbral |
| Información que usa | dos métricas frente a las 4 semanas anteriores | además los dos últimos meses, el día anterior, los otros canales, el nivel y la zona |
| Aprender del negocio | no: hay que reescribirla a mano | sí: se reentrena con las alertas que valide RBE (apartado 7) |

La diferencia frente a la regla sencilla del README (F1 0,15 frente a 1,00) viene sobre todo de la definición:
calendario, evolución de la cadena, variabilidad propia y eventos generales.

## 7. Cómo aportaría más con etiquetas de negocio

**Etiquetas de la regla frente a etiquetas de la empresa**:

| | Etiquetas de nuestra regla (hoy) | Etiquetas de RBE (con feedback) |
|---|---|---|
| De dónde salen | una fórmula fija: umbrales sobre la desviación | personas que revisan cada caso y saben qué pasó |
| Qué aprende el modelo | a reproducir la fórmula | los patrones de las incidencias reales, aunque no sigan ninguna fórmula |
| Techo | la propia regla: como mucho, la imita a la perfección (ya lo hace: F1 1,00) | ninguno fijado: puede corregir a la regla donde se equivoca |
| Qué mide la precisión | acuerdo con la regla | acierto frente a lo que pasó de verdad |

Con una regla fija como "verdad", el modelo tiene poco que aprender: su mejor resultado posible es repetir la regla.
Con etiquetas de la empresa, el modelo descubre lo que la regla no ve, por ejemplo:
- una caída del 35 % en un autoking de autopista, que la regla deja fuera por no llegar a la banda, pero que suele
  ser una avería;
- una subida fuerte que la regla marca y que siempre resulta ser una promoción local, y por tanto no hay que revisarla.

Cómo se pondría en marcha:

1. **Recoger etiquetas**: cada alerta revisada se marca como *sí era* (incidencia real: avería, falta de personal,
   cierre no avisado, fallo de la app de pedidos…) o *falsa alarma* (promoción local, evento en la zona…).
2. **Reentrenar** con esas etiquetas en lugar de, o además de, las de la regla. El modelo aprende lo que la regla no
   sabe, por ejemplo qué caídas de autoking acaban siendo averías o qué subidas son promociones.
3. **Priorizar la revisión**: revisar primero los casos en que el modelo duda (probabilidad 0,3–0,7); son los que
   más enseñan con menos trabajo (aprendizaje activo).
4. **Medir frente a lo real**: con etiquetas, precisión y recall pasan a medir acierto frente a incidencias reales y
   se pueden ajustar umbrales por canal o por tipo de local según el coste de cada error.
5. **Repetir** cada mes: la regla sigue como red de seguridad y para explicar; el modelo decide cada vez mejor.

Limitaciones actuales: sin etiquetas reales, las métricas miden el acuerdo con nuestra definición; y los eventos
mayores que cualquiera del histórico necesitan el paso 4.

## 8. Cómo se usa

```
vigia detectar                 # ≈1-2 min: outputs/anomalias.csv, avisos_red.csv y la web
vigia detectar --sin-modelo    # solo la regla
vigia evaluar                  # test temporal, hiperparámetros y sensibilidad → outputs/evaluacion.txt
vigia servir                   # abre la web con lo ya calculado
```

**`anomalias.csv`**:

| Columna | Contenido |
|---|---|
| `restaurante_id`, `canal`, `fecha`, `tipo`, `score` | formato de entrega |
| `magnitud` | la que más se desvía: ventas o tickets |
| `desviacion_pct` | cambio frente a lo esperado, en % |
| `ventas`, `ventas_referencia`, `tickets`, `tickets_referencia` | real frente a lo esperado (la referencia) |
| `impacto_estimado_eur` | real − esperado, en € |
| `z_ventas`, `z_tickets` | desviación en unidades de variabilidad propia |
| `probabilidad` | probabilidad del modelo |
| `cumple_definicion` | si el día también cumple la regla |
| `tendencia_previa_pct`, `contexto` | si el local ya venía bajando o subiendo en los 14 días anteriores |
| `explicacion` | frase para negocio |

**`avisos_red.csv`**: un aviso por evento general (fecha, ámbito, sentido y cuántos locales se movieron).

**Cambiar un umbral**: bloque `reto` de `config/rbe.yaml`; después `vigia detectar` y `vigia evaluar`.
