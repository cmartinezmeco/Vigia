# Modelo de detección de anomalías

Cómo decide Vigía si un restaurante · canal · día es una anomalía, cómo se entrena el modelo y cómo se valida.

## 1. Enfoque

Sin etiquetas reales no se puede entrenar un modelo directamente, así que trabajamos en dos pasos:

1. **Una regla define qué es una anomalía** y con ella se etiquetan los datos.
2. **Un XGBoost aprende esa definición** a partir del contexto de cada día y es quien decide las alertas.

| | Qué aporta |
|---|---|
| Regla | Definición trazable y explicable, alineada con el reto |
| XGBoost | Probabilidad de anomalía por día, prioriza qué revisar primero y se puede reentrenar con feedback de negocio |

## 2. Qué es una anomalía (la regla)

Un día es anomalía si cumple **las cuatro condiciones** a la vez:

| # | Condición | Parámetro |
|---|---|---|
| 1 | Cambio **material** frente a lo esperado, en ventas o tickets | \|log(real / esperado)\| > **0,5** (por debajo del 61 % o por encima del 165 %) |
| 2 | Cambio **extremo para ese local y canal** | más de **4 veces** su variabilidad habitual |
| 3 | El día **no está explicado** | ver lista abajo |
| 4 | **No es un evento general** | no se desvía a la vez el **20 %** de los locales de su comunidad ni el **4 %** de España (mínimo 8 locales) |

**Lo esperado** = mediana del mismo día de la semana en los **dos últimos meses** (8 semanas, mínimo 5 con dato) × **evolución de la cadena** ese día y en ese canal (mediana de real / esperado en todos los locales). Solo usa el pasado.

**Variabilidad habitual** = rango intercuartílico de la desviación logarítmica de cada serie en días normales (÷ 1,349). Es robusto a atípicos.

**Días explicados** (no pueden ser anomalía, según el README del reto):
- festivos, vísperas y fechas especiales de la provincia del local;
- 24, 25 y 31/12, y 1, 5 y 6/1;
- 8 semanas tras una apertura o alta de canal, y 4 semanas antes de un cierre o baja;
- ±7 días alrededor de cierres de 7 días o más;
- canales pequeños: esperado < 150 € o < 25 tickets.

**Tipo**: `caida` o `subida`, según el signo de la métrica que más se desvía.

Código: `reto.referencia_historica` y `reto.alertas_historicas`. Todos los parámetros están al inicio de `reto.py`.

## 3. Cómo se fijaron los parámetros

| Parámetro | Valor | Justificación |
|---|---|---|
| Ventana | 2 meses | Lo bastante larga para ser estable y lo bastante corta para seguir los cambios de nivel del local |
| Banda | ±0,5 en log | Un día normal se desvía una mediana del 12,7 % (el 90 % de los días, menos del 35 %); ±0,5 queda claramente fuera de ese ruido. En log, las subidas y las caídas son simétricas |
| Variabilidad | ×4 | Codo del análisis de sensibilidad (abajo) |
| Eventos generales | 20 % de la comunidad / 4 % de España | Proporciones, para que valgan igual en comunidades grandes y pequeñas |

**Análisis de sensibilidad** (`vigia evaluar`, sin etiquetas):

| Umbral de variabilidad | ×3 | ×3,5 | **×4** | ×4,5 | ×5 |
|---|---|---|---|---|---|
| Alertas | 10.830 | 8.900 | **6.074** | 3.875 | 2.765 |
| Candidatos que caen en eventos generales | 43 % | 20 % | **10 %** | 11,5 % | 11 % |

- Por debajo de ×4, gran parte de lo que salta son movimientos de toda una zona: es ruido, no problemas del local. A partir de ×4 esa proporción se estabiliza.
- Las ventas tienen colas más gruesas que una distribución normal: en días normales, ×4 se supera en 1 de cada 164 días, frente a 1 de cada 7.894 por puro azar. Por eso no basta con un umbral estadístico: hacen falta también la materialidad y el filtro de eventos generales.

| Banda | ±0,3 | ±0,4 | **±0,5** | ±0,6 | ±0,7 |
|---|---|---|---|---|---|
| Alertas | 6.099 | 6.099 | **6.074** | 5.813 | 5.196 |

±0,5 es el valor más exigente que casi no elimina alertas extremas para el local: garantiza que toda alerta sea un cambio de al menos un −40 % o un +65 %.

## 4. El modelo (XGBoost)

**Qué predice**: la probabilidad de que un restaurante · canal · día sea anomalía según la definición.

**Filas**: cada día con ventas que no está explicado (≈1,1 millones).

**Variables**:

| Grupo | Variables |
|---|---|
| Desviación | cambio de ventas y de tickets frente al último mes y a los dos últimos meses, en % y en unidades de variabilidad propia |
| Local | variabilidad habitual, nivel de venta esperado, desviación del día anterior, desviación de los otros canales del local |
| Cadena | evolución de la cadena ese día, en ventas y en tickets |
| Contexto geográfico | número y proporción de locales de la comunidad y de España que suben o bajan ese día |
| Calendario | canal, día de la semana, mes |

**Configuración**: `XGBClassifier`, 300 árboles, profundidad 6, tasa de aprendizaje 0,08, submuestreo 0,8. El canal se trata como categoría.

**Entrenamiento para la entrega**: validación cruzada por bloques de 4 semanas repartidos en 4 grupos. Cada día lo decide un modelo que no ha visto su bloque. Son alerta los días con probabilidad ≥ 0,5 y el `score` es esa probabilidad × 100.

Código: `clasificador.py`.

## 5. Validación

**Partición temporal**, como nos sugirieron en la mentoría:
- Entrenamiento: julio de 2023 a septiembre de 2025.
- Test: el último año, de octubre de 2025 a septiembre de 2026 (370.349 días, 1.945 anomalías). El modelo no lo ve nunca.

**Resultado en el test** (modelo frente a la definición):

| | F1 | Precisión | Recall | precision@100 |
|---|---|---|---|---|
| **XGBoost** | **0,960** | 0,936 | 0,986 | 1,00 |
| Regla sencilla del README (4 semanas, ±50 %) | 0,128 | 0,070 | 0,788 | – |

| Por canal | autoking 0,993 | domicilio 0,976 | sala 0,938 |
|---|---|---|---|
| **Por tipo** | **caída 0,976** | **subida 0,935** | |

El resultado es estable según lo exigentes que seamos con la probabilidad: entre 0,3 y 0,9, la precisión va de 0,93 a 0,96 y el recall de 0,99 a 0,98.

**Variables más importantes**:
- desviación de tickets frente a los dos últimos meses (86 %);
- cambio material y extremo para el local (4 %);
- locales de España y de la comunidad que se mueven ese día (4 % entre ambas).

**Cómo leerlo**: el 0,96 mide lo bien que el modelo aprende y aplica nuestra definición en datos nuevos. No es un acierto frente a anomalías "reales" etiquetadas, que no tenemos.

## 6. Cómo se usa

```
vigia detectar   # ≈1 min: genera outputs/anomalias.csv y la web
vigia evaluar    # validación temporal + sensibilidad → outputs/evaluacion.txt
vigia servir     # abre la web con lo ya calculado
```

**Columnas de `anomalias.csv`**:

| Columna | Contenido |
|---|---|
| `restaurante_id`, `canal`, `fecha`, `tipo`, `score` | las del formato de entrega |
| `metrica` | la que más se desvía: ventas o tickets |
| `desviacion_pct` | cambio frente a lo esperado, en % |
| `ventas`, `ventas_esperadas`, `tickets`, `tickets_esperados` | real frente a esperado |
| `impacto_estimado_eur` | real − esperado, en € |
| `z_ventas`, `z_tickets` | desviación en unidades de variabilidad propia |
| `probabilidad` | probabilidad del modelo |
| `cumple_definicion` | si el día también cumple la regla |
| `explicacion` | frase para negocio |

**Cambiar un umbral**: está al inicio de `reto.py` (`UMBRAL_Z`, `BANDA_LOG`, `NEUTRO_*`). Después, ejecutar `vigia detectar` y `vigia evaluar`.

**Siguiente paso natural**: si RBE marca alertas como "sí era" o "falsa alarma", el modelo se reentrena con esas etiquetas reales y va más allá de la regla.
