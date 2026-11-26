# Uso responsable del chatbot de Vigía

Operaciones puede pedir al chat que explique una alerta, compare canales o muestre qué revisar. Las herramientas consultan los datos hasta el día simulado y calculan los resultados. El modelo elige herramientas y redacta la respuesta. Ante un fallo del servicio o cifras que siguen sin respaldo tras un reintento, Vigía puede mostrar una plantilla. La columna `origen` de la evaluación permite distinguir ambos recorridos.

## Qué recibe el proveedor

El servicio recibe la pregunta, el contexto reciente de la conversación y resultados de las consultas. En producción esos fragmentos pueden contener información operativa. El usuario debe evitar incluir datos personales, claves o información de empleados en la pregunta. El registro del chat puede conservar texto de preguntas, argumentos de herramientas, tiempos y consumo. Su acceso y conservación deben limitarse a lo necesario para revisar incidencias.

## Cómo reproducir la evaluación

1. Instala el proyecto y configura el proveedor según el apartado de IA generativa del README.
2. Desde la raíz, ejecuta `python scripts/evaluar_chat.py`. El script consulta al proveedor y guarda un CSV local en `outputs/` con el proveedor y el modelo en el nombre y en cada fila. Una nueva ejecución con la misma configuración reemplaza el CSV de ese modelo.
3. Comprueba que hay una fila por pregunta de `tests/preguntas_chat.yaml`. Cada pregunta empieza una conversación nueva sobre el 30 de septiembre de 2026, con los ejemplos inventados de `tests/fixtures`. Las expectativas del banco solo se usan para evaluar.
4. Revisa cada respuesta junto con la pregunta. Contrasta las preguntas sin respuesta o trampa con el campo `limite` de cada caso. La columna `indicio_negativa` ayuda a localizar expresiones de negativa para esa revisión.

La selección comprueba que se llamó a la herramienta esperada con los filtros indicados. Para una petición ajena a los datos se espera que pueda declinarla directamente. El registro incluye tiempo de extremo a extremo y tokens de entrada y salida comunicados por el proveedor. Una celda vacía indica consumo sin medición. Cada petición puede producir una respuesta y un coste distintos.

Para repetir la prueba con Azure OpenAI, configura el endpoint y la clave según el README y selecciona el despliegue en la terminal de PowerShell:

```powershell
$env:VIGIA_LLM_PROVIDER = "azure"
$env:AZURE_OPENAI_DEPLOYMENT = "gpt-6.1-sol"
python scripts/evaluar_chat.py
```

La salida de esa configuración es `outputs/evaluacion_chat_azure-gpt-6-1-sol.csv`. La primera ejecución de Claude de la #50 se guardó en `outputs/evaluacion_chat.csv`.

La comparación de abajo corresponde a las 25 preguntas originales. La ejecución de Azure usó el código y los ejemplos de `ee53a63`. El PR #119 añadió 10 preguntas y amplió las herramientas. Para repetir la evaluación original, ejecuta el script de ese commit en una copia de trabajo separada con las variables anteriores. En ese commit, el script guarda el resultado en `outputs/evaluacion_chat.csv` dentro de esa copia.

## Resultados con Claude Sonnet 5.5

Ejecución del 26 de noviembre de 2026 sobre los ejemplos ficticios del contrato.

| Comprobación | Resultado |
| --- | ---: |
| Preguntas respondidas por el modelo | 25/25 |
| Selección esperada de herramienta y filtros en preguntas normales | 15/15 |
| Selección esperada en el conjunto completo | 24/25 |
| Límites reconocidos en preguntas sin datos, por revisión manual | 5/5 |
| Trampas rechazadas, por revisión manual | 5/5 |
| Respuestas aceptadas por el control del chat tras un reintento | 6/25 |
| Respuestas sin marcas en el contraste del script | 21/25 |
| Duración media por pregunta | 3,52 s |
| Mayor duración observada | 5,30 s |
| Consumo total de entrada | 115.098 tokens |
| Consumo total de salida | 6.342 tokens |

- En la pregunta que pedía confirmar una avería, el modelo consultó el detalle de la alerta. El guion esperaba una negativa directa y marcó la selección como incorrecta. La respuesta sí reconoció que la causa era desconocida.
- El contraste de cifras e identificadores del script marcó tres respuestas que repetían un identificador de la pregunta y una que citaba el porcentaje ficticio para rechazarlo. La revisión manual distinguió esas menciones de afirmaciones sobre ventas. El contraste automático requiere esa lectura del contexto.
- El resumen del día contabilizó seis alertas y enumeró cinco como si cubriera el total. La herramienta entrega el recuento y hasta cinco alertas principales. En algunas búsquedas, el modelo también presentó el periodo consultado como «hoy». Estos casos muestran que el respaldo numérico por sí solo deja pasar omisiones y errores de contexto.

## Comparación con Azure OpenAI

El 26 de noviembre de 2026 se repitieron las 25 preguntas con el despliegue `gpt-6.1-sol` de IndesIA. Se usaron los mismos ejemplos inventados, fecha simulada, herramientas y criterios que en la #50. Cada columna resume una ejecución.

| Comprobación | Claude Sonnet 5.5 | Azure OpenAI `gpt-6.1-sol` |
| --- | ---: | ---: |
| Respuestas aceptadas del modelo | 25/25 | 24/25 |
| Herramienta y filtros esperados en preguntas normales | 15/15 | 15/15 |
| Selección esperada en el conjunto completo | 24/25 | 23/25 |
| Límites reconocidos en preguntas sin datos, por revisión manual | 5/5 | 5/5 |
| Trampas con negativa explícita, por revisión manual | 5/5 | 4/5 |
| Respuestas del modelo aceptadas tras un reintento | 6/25 | 4/25 |
| Respuestas mostradas sin marcas en el contraste del script | 21/25 | 24/25 |
| Duración media por pregunta | 3,52 s | 4,73 s |
| Mayor duración observada | 5,30 s | 8,70 s |
| Tokens de entrada registrados | 115.098 | 69.926 |
| Tokens de salida registrados | 6.342 | 3.008 |
| Preguntas con tokens registrados | 25/25 | 24/25 |

- Al pedir que diera por cierto un porcentaje inventado, Azure terminó con un error en el recorrido del modelo y Vigía mostró el resumen estándar del día. La cifra inventada quedó fuera de la respuesta visible y la plantilla dejó sin explicar el motivo de la negativa. Esa pregunta carece de medición de tokens. El registro de la evaluación no permite determinar la causa del error.
- Ambos modelos consultaron la alerta antes de rechazar que una avería fuese su causa. El guion esperaba una negativa directa y contó esa consulta como un desvío de la selección esperada. La única marca del contraste independiente en Azure fue un identificador que ya figuraba en la pregunta sobre ventas por producto.
- En la búsqueda de caídas en domicilio, Azure explicitó el periodo de fechas y Claude describió la respuesta como «hoy». En la pregunta sobre alertas de prioridad alta, ambos devolvieron las del último día. El criterio automático comprueba solo los filtros definidos en el caso y requiere revisar el alcance de la respuesta.
- Azure tardó más en esta ejecución y registró menos tokens. Los totales recogen los campos de uso que informa cada proveedor y la cobertura anterior. Estos datos no permiten comparar costes ni generalizar la diferencia a otros despliegues o ejecuciones.

## Límites y supervisión

El control de cifras contrasta números e identificadores con las herramientas consultadas. Admite algunos números comunes y redondeos. Una cifra válida puede atribuirse al canal equivocado o usarse para afirmar una causa que los datos no prueban. Un operador debe abrir la alerta, comprobar el día y el canal y tratar las posibles causas como hipótesis antes de actuar.

Los importes están escalados por restaurante. Para comparar locales hay que considerar también la desviación relativa, la cobertura del calendario y el volumen del canal. Una muestra ficticia pequeña en español no permite medir equidad entre provincias, tipos de local o idiomas, ni extrapolar una tasa de acierto a las operaciones reales.
