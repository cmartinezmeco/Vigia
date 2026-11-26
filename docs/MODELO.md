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
| Test temporal del sistema | entrena 07/2023–09/2025 · test **10/2025–09/2026** | etiquetas de nuestra regla | F1 **0,993** · precisión 1,000 · recall 0,987 · precision@100 1,00 |
| Mismo test sin el filtro final | igual | etiquetas de nuestra regla | F1 0,965 · precisión 0,945 · recall 0,987 |
| Regla sencilla del README | test 10/2025–09/2026 | etiquetas de nuestra regla | F1 0,128 · precisión 0,070 · recall 0,788 |
| Búsqueda de hiperparámetros | entrena hasta 09/2024 · elige con **10/2024–09/2025** · test **10/2025–09/2026** | etiquetas de nuestra regla | 8 configuraciones entre 0,999 y 1,000 en validación; la elegida, 0,999 en test |
| Análisis de sensibilidad de los umbrales | todo el periodo | nada (no usa etiquetas): cuenta alertas y días de evento general | codo en ×4; ±0,5 casi no quita alertas |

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
| 1 | Cambio **material** frente a lo esperado, en ventas o tickets | \|log(real / esperado)\| > **0,5** (por debajo del 61 % o por encima del 165 %) |
| 2 | Cambio **extremo para ese local y canal** | más de **4 veces** su variabilidad habitual |
| 3 | El día **no está explicado** | paso 1 |
| 4 | **No es un evento general** | no se mueve a la vez el **20 %** de los locales de su comunidad ni el **4 %** de España (mínimo 8 locales) |

- **Lo esperado** = mediana del mismo día de la semana en los **dos últimos meses** (8 semanas, mínimo 5 con dato) ×
  **evolución de la cadena** ese día y canal (mediana de real / esperado en todos los locales). Solo usa el pasado.
- **Variabilidad habitual** = rango intercuartílico de la desviación logarítmica de la serie en días normales (÷ 1,349).
- **Tipo**: `caida` o `subida`, según el signo de la métrica que más se desvía.

**Días explicados** (README del reto): festivos, vísperas y fechas especiales de la provincia del local; 24, 25 y
31/12 y 1, 5 y 6/1; 8 semanas tras una apertura o alta de canal y 4 antes de un cierre o baja; ±7 días alrededor de
cierres de 7 días o más; canales pequeños (esperado < 150 € o < 25 tickets).

Código: `reto.referencia_historica` y `reto.alertas_historicas`. Umbrales: bloque `reto` de `config/rbe.yaml`.

## 3. Cómo se fijaron los umbrales

| Parámetro | Valor | Justificación |
|---|---|---|
| Ventana | 2 meses | Estable y a la vez sigue los cambios de nivel del local |
| Banda | ±0,5 en log | Un día normal se desvía una mediana del 12,7 % (el 90 %, menos del 35 %); ±0,5 queda fuera de ese ruido y trata igual subidas y caídas |
| Variabilidad | ×4 | Codo del análisis de sensibilidad |
| Eventos generales | 20 % comunidad / 4 % España | Proporciones: valen igual en comunidades grandes y pequeñas |

**Análisis de sensibilidad** (`vigia evaluar`, todo el periodo, sin etiquetas):

| Umbral de variabilidad | ×3 | ×3,5 | **×4** | ×4,5 | ×5 |
|---|---|---|---|---|---|
| Alertas | 10.830 | 8.900 | **6.074** | 3.875 | 2.765 |
| Candidatos en eventos generales | 43 % | 20 % | **10 %** | 11,5 % | 11 % |

| Banda | ±0,3 | ±0,4 | **±0,5** | ±0,6 | ±0,7 |
|---|---|---|---|---|---|
| Alertas | 6.099 | 6.099 | **6.074** | 5.813 | 5.196 |

- Por debajo de ×4, gran parte de lo que salta son movimientos de toda una zona. A partir de ×4 se estabiliza.
- Las ventas tienen colas gruesas: en días normales ×4 se supera 1 de cada 164 días (por azar, 1 de cada 7.894). Por
  eso un umbral estadístico no basta: hacen falta la materialidad y el filtro de eventos generales.
- ±0,5 es la banda más exigente que casi no elimina alertas extremas: toda alerta es al menos −40 % o +65 %.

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

**Variables más importantes**: desviación de tickets frente a los dos últimos meses (86 %), cambio material y extremo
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
- Test: **01/10/2025 – 30/09/2026** (370.322 días, 1.948 anomalías según la definición). El modelo no lo ve nunca.

| | F1 | Precisión | Recall | precision@100 |
|---|---|---|---|---|
| **Sistema (XGBoost + paso 4)** | **0,993** | **1,000** | 0,987 | 1,00 |
| XGBoost sin el paso 4 | 0,965 | 0,945 | 0,987 | – |
| Regla sencilla del README (4 semanas, ±50 %) | 0,128 | 0,070 | 0,788 | – |

Por canal: autoking 0,999 · domicilio 0,998 · sala 0,988. Por tipo: caída 1,000 · subida 0,983. El resultado apenas
cambia con el umbral de probabilidad: entre 0,3 y 0,9, precisión 1,00 y recall de 0,99 a 0,97.

### 5.2 Hiperparámetros

Tres tramos para no usar el test al elegir: entrenamiento hasta 09/2024, **elección con 10/2024 – 09/2025** y test el
último año.

| Configuración | F1 validación |
|---|---|
| **Actual** (prof. 6, 300 árboles, lr 0,08, hoja 10) | **1,000** |
| Simple (prof. 4, 200, lr 0,1, hoja 50) | 0,999 |
| Prof. 4, 500, lr 0,05, hoja 10 | 1,000 |
| Prof. 6, 200, lr 0,1, hoja 10 | 0,999 |
| Prof. 6, 500, lr 0,05, hoja 50 | 1,000 |
| Prof. 8, 300, lr 0,08, hoja 10 | 1,000 |
| Prof. 8, 500, lr 0,05, hoja 50 | 1,000 |
| Prof. 10, 300, lr 0,05, hoja 20 | 1,000 |

Elegida: la actual, con **F1 0,999 en test**. Las ocho configuraciones, de muy simples a muy complejas, quedan a
menos de 0,001: el resultado no depende de los hiperparámetros.

### 5.3 Dónde se equivoca el modelo

Sin el paso 4, **todas** sus falsas alarmas (113 en el test) son días de evento general. En el año de validación se
concentran en 9 fechas; solo el **apagón del 28/04/2025** aporta 225, con el 57 % de los locales de cada comunidad
afectada cayendo a la vez. El modelo nunca vio un evento así al entrenar y, como los árboles no extrapolan, lo trató
como cientos de anomalías sueltas. Por eso los eventos generales se separan con una regla y se presentan como avisos
de red.

## 6. Qué aporta el modelo (y qué no)

**Qué no aporta hoy**: un criterio distinto. Aprende de la regla, así que no puede saber más que ella; con el paso 4
sus alertas coinciden con la definición. `vigia detectar --sin-modelo` da prácticamente la misma lista.

**Qué sí aporta**:

| | Solo la regla | Con el modelo |
|---|---|---|
| Respuesta | sí / no | probabilidad: ordena las alertas y muestra los casos al borde del umbral |
| Información que usa | dos métricas frente a dos meses | además el último mes, el día anterior, los otros canales, el nivel y la zona |
| Aprender del negocio | no: hay que reescribirla a mano | sí: se reentrena con las alertas que valide RBE (apartado 7) |

La diferencia frente a la regla sencilla del README (F1 0,13 frente a 0,99) viene sobre todo de la definición:
calendario, evolución de la cadena, variabilidad propia y eventos generales.

## 7. Cómo aportaría más con etiquetas de negocio

**Etiquetas de la regla frente a etiquetas de la empresa**:

| | Etiquetas de nuestra regla (hoy) | Etiquetas de RBE (con feedback) |
|---|---|---|
| De dónde salen | una fórmula fija: umbrales sobre la desviación | personas que revisan cada caso y saben qué pasó |
| Qué aprende el modelo | a reproducir la fórmula | los patrones de las incidencias reales, aunque no sigan ninguna fórmula |
| Techo | la propia regla: como mucho, la imita a la perfección (ya lo hace: F1 0,99) | ninguno fijado: puede corregir a la regla donde se equivoca |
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
| `metrica` | la que más se desvía: ventas o tickets |
| `desviacion_pct` | cambio frente a lo esperado, en % |
| `ventas`, `ventas_esperadas`, `tickets`, `tickets_esperados` | real frente a esperado |
| `impacto_estimado_eur` | real − esperado, en € |
| `z_ventas`, `z_tickets` | desviación en unidades de variabilidad propia |
| `probabilidad` | probabilidad del modelo |
| `cumple_definicion` | si el día también cumple la regla |
| `tendencia_previa_pct`, `contexto` | si el local ya venía bajando o subiendo en los 14 días anteriores |
| `explicacion` | frase para negocio |

**`avisos_red.csv`**: un aviso por evento general (fecha, ámbito, sentido y cuántos locales se movieron).

**Cambiar un umbral**: bloque `reto` de `config/rbe.yaml`; después `vigia detectar` y `vigia evaluar`.
