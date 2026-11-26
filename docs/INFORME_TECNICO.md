# Informe técnico · Prototipo sintético

Este documento conserva los experimentos del prototipo inicial con datos inventados. Para la metodología, las salidas y las métricas de la entrega del reto, consulta el [informe técnico de Vigía con datos de RBE](INFORME_TECNICO_RBE.md).

Reto Restaurant Brands Europe · IndesIAhack 2026. Este informe cubre lo que pide el enunciado: metodología, supuestos,
métricas, limitaciones, recomendaciones para productivizar y controles contra falsos positivos.

## 1. Planteamiento

El enunciado advierte de que no es solo detección de valores atípicos: el valor está en separar alertas útiles de
ruido, explicarlas y ordenarlas. Por eso el sistema se organiza alrededor de una pregunta previa a cualquier detector:
**¿qué era lo esperado para este restaurante, este canal y este día?** Si esa respuesta es buena, detectar es comparar
y explicar es contar la comparación.

Se trabaja con una serie por restaurante y canal, más una serie total por restaurante. Las métricas son ventas,
tickets y ticket medio (ventas / tickets). Las alertas se emiten sobre ventas; tickets y ticket medio explican la palanca.

## 2. Metodología

### 2.1 Patrón esperado (`baseline.py`)

Se trabaja en logaritmos, de modo que las desviaciones son porcentajes y los efectos se suman. Al logaritmo de la
métrica se le restan tres capas:

1. **Lo habitual del local.** Mediana de los mismos días de la semana anteriores, excluyendo festivos y eventos.
   - Referencia rápida: 6 semanas previas (retardos de 7 a 42 días). Sigue de cerca al local.
   - Referencia lenta: semanas 5 a 12 hacia atrás (retardos de 35 a 84 días). Es «cómo estaba antes»: un cambio
     reciente no la contamina, así que la desviación se mantiene visible durante semanas.
2. **Calendario.** Efecto de festivo, periodo no lectivo, evento y campaña, estimado por canal con regresión de Huber
   sobre toda la red. Se estima de forma iterativa (estimar, descontar, volver a estimar; 3 pasadas) porque una campaña
   larga acaba entrando en la propia referencia y su efecto se subestimaría en una sola pasada.
3. **Restaurantes comparables.** Mediana de la desviación de los locales del mismo país y canal, en dos partes:
   - la parte lenta (mediana móvil de 7 días) se resta siempre: recoge la deriva estacional común;
   - la parte diaria (lluvia, huelga, partido) solo se resta si supera 1,5 veces su error estándar. Sin ese umbral,
     la mediana de un grupo pequeño mete más ruido del que quita: en nuestras pruebas con datos sin anomalías, restarla siempre daba entre 4 y 10 veces más días falsamente raros.

La desviación que queda se divide entre la variabilidad normal de la serie: 1,4826 × mediana móvil de la desviación
absoluta en los 182 días anteriores, con un suelo del 3,5 %. El resultado es la **rareza** (un z robusto), comparable
entre series grandes y pequeñas.

Todo es causal: para puntuar el día *t* solo se usan días anteriores. Lo comprueba el test `test_no_hay_fuga_de_futuro`,
que recorta el histórico y verifica que la rareza de los días comunes no cambia. La única excepción son los efectos de
calendario, que se estiman con todo el periodo y se pueden congelar con `fecha_corte_ajuste`.

### 2.2 Detección (`detect.py`)

| Tipo | Regla |
|---|---|
| Día atípico | rareza ≥ 4 frente a la referencia rápida y desviación ≥ 12 %. Días contiguos del mismo signo forman un episodio (máx. 4 días) |
| Cambio de nivel o tendencia | dos acumuladores CUSUM bilaterales: vía rápida (escalones) y vía lenta (derivas). La alarma exige además persistencia (5 de los últimos 7 días del mismo signo) y tamaño mínimo (7 % o 10 %) |
| Nivel frente a tendencia | pendiente de la desviación tras el inicio: si más del 40 % de la desviación final se gana después de empezar, es deriva gradual; si no, escalón |
| Vuelta a niveles previos | cambio de signo contrario entre 20 y 130 días después de otro en la misma serie |
| Mercado | movimiento común del grupo ≥ 5 veces su error y ≥ 10 %, con al menos 6 restaurantes |

Detalles que importan:

- En CUSUM cada día se recorta a ±3 de rareza, para que un único día extremo no dispare un cambio persistente.
- Cada vía tiene una holgura mínima absoluta (3 % y 6 %): lo que la estacionalidad propia de un local puede moverlo
  en ese horizonte no se acumula.
- Un cambio del mismo signo que reaparece antes de 45 días se fusiona con el anterior: es el mismo episodio.
- Dentro de un cambio sostenido, un día solo cuenta como atípico si destaca sobre el nuevo nivel.
- A los 56 días el episodio se cierra como «nueva normalidad».
- Arranque en frío: una serie no se puntúa hasta tener 70 días de histórico (aperturas).

**Isolation Forest** sobre (rareza de ventas, rareza de tickets, rareza de ticket medio, rareza lenta) da un percentil
de rareza conjunta. No decide alertas; alimenta la confianza.

### 2.3 Priorización (`prioritize.py`)

`prioridad = 100 × I^0,5 × S^0,3 × P^0,2 × ajustes`

- **I, euros en juego**: |impacto| / (|impacto| + 2.500 €). El impacto es real menos esperado en el episodio; si la
  alerta sigue abierta se usa el mayor entre el acumulado y la proyección a 4 semanas.
- **S, severidad**: desviación relativa a la variabilidad normal de la serie, saturada.
- **P, persistencia**: días / 21, entre 0,15 y 1.
- **Ajustes**: subidas × 0,7; vueltas a nivel × 0,35; cambios ya cerrados × 0,9.

La media geométrica exige algo de las tres componentes. Agrupación: si cae el restaurante entero, una alerta con sus
canales dentro; si un solo canal explica al menos el 60 % del impacto, manda la del canal. En el conjunto de prueba
esto reduce 985 episodios a 463 alertas principales.

**Confianza** (alta, media, baja), con su motivo: duración, confirmación del segundo modelo, cercanía a un festivo
(posible puente) e historial de alertas de la serie.

### 2.4 Explicación (`explain.py`, `genai.py`)

Plantillas deterministas producen título, explicación y recomendación. La palanca sale de la identidad
ventas = tickets × ticket medio. Las recomendaciones son reglas por canal, sentido y palanca, y siempre se formulan
como «qué revisar».

La IA generativa es opcional y está acotada: recibe fichas de hechos, tiene prohibido añadir cifras o causas, y cada
número de su respuesta se comprueba contra las fichas. Si el control falla se descarta la respuesta.

## 3. Supuestos

- Los datos llegan (o se agregan) a restaurante · día · canal. Un día sin fila entre el primer y el último dato de un local abierto se interpreta como venta cero.
- El calendario trae indicadores 0/1 por país (y por marca si hay campañas).
- Los restaurantes de un mismo país y canal comparten los choques externos diarios.
- Las anomalías son poco frecuentes: la mediana y el MAD resisten hasta un tercio de datos contaminados en la ventana.
- Hay al menos 12 semanas de histórico por serie para la referencia lenta.

## 4. Métricas

Datos: conjunto sintético por defecto (`vigia generar`, semilla 7). 48 restaurantes, 209 series, 728 días,
535 anomalías inyectadas: 469 puntuales, 32 cambios de nivel, 19 de tendencia y 15 choques de mercado.

Criterio de acierto (`evaluate.py`): una alerta acierta si coincide con un evento etiquetado del mismo restaurante,
canal compatible y misma familia (puntual con ±1 día; cambio si empieza entre 7 días antes y 28 después). Una alerta
que toca un evento real de otra familia cuenta como neutra. Se evalúan solo las alertas principales.

| Familia | Precisión | Cobertura | F1 |
|---|---|---|---|
| Global, por evento | 0,852 | 0,680 | 0,757 |
| Días atípicos | 0,884 | 0,655 | 0,752 |
| Cambios de nivel y tendencia | 0,697 | 0,902 | 0,786 |
| Mercado | 0,786 | 0,733 | 0,759 |
| Celda restaurante · día (puntuales) | 0,919 | 0,621 | 0,741 |

| Top K por prioridad | Precisión | Cobertura |
|---|---|---|
| 10 | 1,00 | 0,02 |
| 25 | 1,00 | 0,05 |
| 50 | 0,94 | 0,09 |
| 100 | 0,94 | 0,18 |

- Anticipación: cambio de nivel, aviso a los 8 días (mediana; p90 30). Cambio de tendencia, a los 29 (p90 42).
- Tipo bien clasificado: 100 % de los cambios de nivel detectados y 81 % de los de tendencia.
- Cobertura de días atípicos por tamaño: 10 % por debajo del 25 %; 46 % entre 25 y 40 %; 85 % entre 40 y 60 %; 91 % por encima del 60 %.
- Falsas alarmas sin anomalías (generador con las inyecciones a cero, semilla 11): 82 alertas principales en 48 restaurantes y 1,7 años, en torno a 1 por restaurante y año; 58 de prioridad baja, 20 media, 4 alta.
- Otras semillas (1, 2, 3): F1 global 0,70, 0,73 y 0,73.
- Sin ajuste por comparables (`ajuste_comparables: false`): F1 0,67. La capa de comparables aporta unos 8 puntos.

**Estas cifras se miden sobre datos generados por el propio proyecto. El generador y el detector comparten supuestos
(efectos multiplicativos, calendario por país), así que no predicen el resultado con datos reales.** Sirven para
comprobar que el pipeline funciona, comparar variantes y fijar umbrales de partida.

Sin etiquetas, el enunciado propone backtesting y revisión experta del top de alertas. El ranking y la aplicación están
pensados para eso: revisar las 20 primeras con negocio.

## 5. Controles contra falsos positivos

1. Calendario descontado antes de medir: un festivo o una campaña no generan alerta.
2. Comparables: lo que le pasa a todo el país es una alerta de mercado, no una por local.
3. Doble condición en días atípicos: rareza y tamaño mínimo. Un 13 % en un local muy estable no basta por rareza sola, ni un 30 % en un canal muy ruidoso por tamaño solo.
4. Persistencia y tamaño mínimo en cambios, con recorte de días extremos.
5. Holgura absoluta contra la deriva estacional propia.
6. Episodios y agrupación: una alerta por problema.
7. Confianza visible, con aviso de posible puente.
8. Arranque en frío para aperturas; los días fuera del periodo de actividad no cuentan.
9. Prioridad: los falsos positivos que quedan caen abajo (94 de las 100 primeras alertas son reales).

## 6. Limitaciones

1. No hay validación con datos reales.
2. Estacionalidad anual propia de cada local: con 2 años no se puede aprender. Es la principal causa de falsos cambios de tendencia.
3. Grano diario. El agregador admite tramo horario; la detección por franja no está hecha.
4. Sin causas: se dice qué revisar, no por qué ocurrió.
5. Efecto de calendario único por tipo de día y canal: Navidad pesa igual que un festivo cualquiera.
6. Los cambios de tendencia tardan unas 4 semanas en avisarse; es el precio de no confundirlos con ruido.
7. Anomalías pequeñas en canales pequeños no se distinguen del ruido diario.
8. Los efectos de calendario se estiman con todo el periodo, salvo que se fije `fecha_corte_ajuste`.
9. El copilot generativo está probado con modelos simulados, no con una API real.

## 7. Recomendaciones para productivizar

- **Ejecución diaria incremental.** El cálculo es causal: basta recalcular la última ventana cada mañana y conservar el estado de los episodios abiertos.
- **Ciclo de retroalimentación.** Que Operaciones marque cada alerta como útil o no. Con unos cientos de marcas se puede entrenar un clasificador sobre las señales actuales y recalibrar umbrales por marca y canal (`calibrar.py` ya hace la parte de umbrales).
- **Calendario vivo.** Campañas locales, obras, aperturas de competencia y meteorología como indicadores: cada uno que entra es una fuente menos de falsos positivos.
- **Perfil estacional por local** cuando haya 3 años o más.
- **Tramo horario y producto**, para acotar el problema (una caída solo en cenas, un producto sin stock).
- **Integración** con Power BI o Teams a partir de `alertas.csv`. El enunciado lo deja fuera del hackathon.
- **Gobierno de la IA.** Registrar pregunta, fichas enviadas y respuesta; mantener el control de cifras y la plantilla como respaldo.
- **Seguimiento del propio sistema.** Número de alertas por semana y tasa de alertas marcadas como útiles; si se dispara el volumen, suele ser un problema de datos.
