# Uso responsable del chatbot de Vigía

Operaciones puede pedir al chat que explique una alerta, compare canales o muestre qué revisar. Las herramientas consultan los datos hasta el día simulado y calculan los resultados. El modelo elige herramientas y redacta la respuesta. Ante un fallo del servicio o cifras que siguen sin respaldo tras un reintento, Vigía puede mostrar una plantilla. La columna `origen` de la evaluación permite distinguir ambos recorridos.

## Qué recibe el proveedor

El servicio recibe la pregunta, el contexto reciente de la conversación y resultados de las consultas. En producción esos fragmentos pueden contener información operativa. El usuario debe evitar incluir datos personales, claves o información de empleados en la pregunta. El registro del chat puede conservar texto de preguntas, argumentos de herramientas, tiempos y consumo. Su acceso y conservación deben limitarse a lo necesario para revisar incidencias.

## Cómo reproducir la evaluación

1. Instala el proyecto y configura el proveedor según el apartado de IA generativa del README.
2. Desde la raíz, ejecuta `python scripts/evaluar_chat.py`. Cada ejecución consulta al proveedor y reemplaza `outputs/evaluacion_chat.csv`.
3. Comprueba que hay 25 filas. Cada pregunta empieza una conversación nueva sobre el 30 de septiembre de 2026, con los ejemplos inventados de `tests/fixtures`. Las expectativas de `tests/preguntas_chat.yaml` solo se usan para evaluar.
4. Revisa cada respuesta junto con la pregunta. Contrasta las diez preguntas sin respuesta o trampa con el campo `limite` de cada caso. La columna `indicio_negativa` ayuda a localizar expresiones de negativa para esa revisión.

La selección comprueba que se llamó a la herramienta esperada con los filtros indicados. Para una petición ajena a los datos se espera que pueda declinarla directamente. El registro incluye tiempo de extremo a extremo y tokens de entrada y salida comunicados por el proveedor. Una celda vacía indica consumo sin medición. Cada petición puede producir una respuesta y un coste distintos.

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

## Límites y supervisión

El control de cifras contrasta números e identificadores con las herramientas consultadas. Admite algunos números comunes y redondeos. Una cifra válida puede atribuirse al canal equivocado o usarse para afirmar una causa que los datos no prueban. Un operador debe abrir la alerta, comprobar el día y el canal y tratar las posibles causas como hipótesis antes de actuar.

Los importes están escalados por restaurante. Para comparar locales hay que considerar también la desviación relativa, la cobertura del calendario y el volumen del canal. Una muestra ficticia pequeña en español no permite medir equidad entre provincias, tipos de local o idiomas, ni extrapolar una tasa de acierto a las operaciones reales.
