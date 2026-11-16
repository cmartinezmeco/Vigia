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
| Factor común del grupo | Restaurantes comparables, mercado | Lo que les pasa a todos los locales del país a la vez |
| CUSUM | Desviación que se va acumulando | Muchos días un poco por debajo suman una señal clara |
| Ventana de confirmación | Días que lleva | Cuánto tiempo dura ya |
| Impacto estimado | Euros en juego | Lo vendido menos lo que se habría vendido en condiciones normales |
| Proyección a 4 semanas | Si sigue igual | Lo que supondría si el nivel actual se mantiene 4 semanas más |
| Descomposición tickets × ticket medio | Palanca | Viene de que entran menos clientes, o de que gastan menos |
| Score | Prioridad, de 0 a 100 | Combina euros en juego, cuánto se sale de lo normal y duración |
| Percentil del Isolation Forest | Confirmada por el segundo modelo | Dos métodos distintos coinciden |
| Falso positivo | Alerta que no era nada | Por eso cada alerta lleva su confianza |
| Precision | Precisión | De cada 100 alertas, cuántas eran anomalías reales |
| Recall | Cobertura | De cada 100 anomalías reales, cuántas se avisaron |
| Cold start | En observación | Local nuevo: aún no hay histórico para saber qué es lo habitual |
