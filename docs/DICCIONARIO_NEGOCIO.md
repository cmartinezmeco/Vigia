# Diccionario técnico → negocio

El principio de diseño del reto: el resultado debe ser intuitivo para cualquier equipo de negocio. Esta es la
traducción que aplica Vigía. La columna de la izquierda no aparece nunca en pantalla; lo comprueba el test
`test_explicaciones_sin_jerga_tecnica`.

| En el código | En pantalla | Cómo se le explica a negocio |
|---|---|---|
| Baseline, valor esperado | Lo habitual | Lo que ese restaurante y canal suele vender ese día de la semana, ya ajustado por festivos y campañas |
| Residuo | Diferencia frente a lo habitual | Lo que vendiste menos lo que era normal vender |
| z robusto, MAD | Cuánto se sale de lo normal | Cada local tiene su propia variación; un 15 % es mucho en uno estable y poco en uno irregular |
| Outlier puntual | Día atípico | Uno o pocos días muy lejos de lo habitual |
| Change point de nivel | Cambio de nivel sostenido | Las ventas saltan a otro nivel y se quedan ahí |
| Change point de pendiente | Cambio de tendencia | Las ventas se alejan poco a poco, semana tras semana |
| Recuperación tras cambio temporal | Vuelta a niveles previos | El episodio anterior se ha cerrado |
| Desviación agregada de la comunidad por semanas | Movimiento de zona | Toda una comunidad lleva varias semanas por encima o por debajo de lo habitual; sus locales no se avisan uno a uno por lo mismo |
| Descuento de la estacionalidad anual propia | Ya le pasaba el año pasado | Si un local vende más cada verano, el verano no es un cambio: se compara con cómo se desviaba en esas semanas el año anterior |
| Factor común del grupo | Restaurantes comparables, mercado | Lo que les pasa a todos los locales del país a la vez |
| CUSUM | Desviación que se va acumulando | Muchos días un poco por debajo suman una señal clara |
| Ventana de confirmación | Días que lleva | Cuánto tiempo dura ya |
| Impacto estimado | Euros en juego | Lo vendido menos lo que se habría vendido en condiciones normales |
| Proyección a 4 semanas (prototipo sintético) | Si sigue igual | Estimación del prototipo. En la ficha de una alerta diaria se muestra la diferencia observada frente a lo habitual ese día. |
| Descomposición tickets × ticket medio | Palanca | Viene de que entran menos clientes, o de que gastan menos |
| Score | Prioridad, de 0 a 100 | Combina euros en juego, cuánto se sale de lo normal y duración |
| Percentil del Isolation Forest | Confirmada por el segundo modelo | Dos métodos distintos coinciden |
| Falso positivo | Alerta que no era nada | Por eso cada alerta lleva su confianza |
| Precision | Precisión | De cada 100 alertas, cuántas eran anomalías reales |
| Recall | Cobertura | De cada 100 anomalías reales, cuántas se avisaron |
| Cold start | En observación | Local nuevo: aún no hay histórico para saber qué es lo habitual |
| Mediana de las 8 semanas previas | Lo esperado | Lo que vendió ese local y canal el mismo día de la semana en las 8 semanas anteriores (el valor central, para que un día raro no lo mueva) |
| Factor de la cadena por canal | Toda la cadena en ese canal | Cuánto se movió ese día la cadena entera en sala, domicilio o autoking; ya está descontado en lo esperado |
| Desviación mediana de la comunidad | Restaurantes comparables | Los demás locales de la misma comunidad con ese canal, ese día |
| Día neutro, evento general | Día compartido, aviso de red | Muchos locales de una comunidad o de España se mueven a la vez: no es una alerta de cada local |
| Tendencia previa | Ya venía bajando o subiendo | Los 14 días anteriores ya estaban por debajo o por encima de lo esperado |
| Hipótesis de causa | Conviene revisar… | Lo que encaja con las cifras; nunca se da como causa segura |

## La alerta diaria en la entrega y en la aplicación

Cada alerta de `anomalias.csv` lleva tres textos, redactados en `src/vigia/explain.py` sin IA y con las mismas
cifras que sus columnas:

- **explicacion** (breve, para la lista): qué pasó (canal, día y sentido), cuánto (desviación en %), frente a qué
  (lo esperado en €) y cuánto supone (impacto en €).
  *«La sala vendió un 66,9 % menos de lo esperado (1.055 € frente a 3.193 €) el martes 11 jun 2024. Impacto
  estimado: −2.137 €.»*
- **recomendacion** (qué revisar, siempre como hipótesis y según el canal):
  - Domicilio: plataformas de reparto (tienda pausada u horario), radio de reparto y tiempos.
  - Autoking: carril (interfono, accesos u obras), caja y tiempos de servicio.
  - Sala: apertura en su horario, aforo disponible y personal.
  - Si lo que cambia es el ticket medio: precios, promociones y productos más caros.
  - Se añade si hay alerta en otros canales del local, si la zona también se movió, si coincide con un puente o
    un fin de semana largo, o si ya venía bajando.
- **detalle** (ampliada, para la ficha): si cambian los tickets o el ticket medio, de dónde sale lo esperado, qué se
  ha comprobado del calendario, si otros locales de la comunidad se movieron, cómo les fue a los comparables y si
  hay alerta en otros canales del mismo local.

Formato: miles con punto, decimales con coma, signo menos «−» y euros sin decimales (`1.234 €`, `−12,5 %`).

## Palabras que no pueden salir en los textos

Lo comprueba `tests/test_explicacion.py`: z-score, z robusto, CUSUM, outlier, baseline, residuo, MAD, Isolation,
XGBoost, clasificador, modelo, probabilidad, score, mediana, percentil, logaritmo, umbral y desviación típica
(ni valores vacíos como «nan» o «None»).
