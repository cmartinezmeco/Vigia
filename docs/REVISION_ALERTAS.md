# Revisión manual de alertas

Issue #35. Primera pasada del 26 de noviembre de 2026. La muestra reúne 20 alertas distintas entre las 100 primeras por puntuación de la ejecución de `vigia detectar` con XGBoost en `f764214`. Los resultados de esta primera pasada son preliminares.

## Método

- Se seleccionó una alerta cada cinco puestos desde el primero, conservando el orden del CSV en los empates. La muestra contiene 17 alertas de Sala, 2 de Domicilio y 1 de Autoking, con 17 subidas y 3 caídas.
- Cada persona revisa 12 alertas, con 4 en común para comparar las clasificaciones de forma independiente. Las atribuciones se anotan en las hojas locales de trabajo.
- Se contrastan la métrica que dispara la alerta, el calendario provincial, los avisos de red, el volumen esperado, otros canales y los días cercanos. Como referencia independiente se usa la mediana del mismo día de la semana de las ocho semanas previas, excluyendo festivos, vísperas y fechas especiales. Si hay datos, se comparan también los días equivalentes de las 52 y 104 semanas previas.

## Primera pasada

| Clasificación | Alertas |
|---|---:|
| Clara | 8 |
| Dudosa | 4 |
| Explicada por calendario | 0 |
| Día compartido | 0 |
| Canal pequeño | 0 |
| Problema de datos | 0 |
| Total revisadas | 12 |

En tres casos dudosos se observaron desviaciones del mismo sentido en fechas comparables de años anteriores. Conviene contrastar este patrón con un calendario local más completo antes de proponer una regla de exclusión. En el cuarto, varios locales de la misma comunidad se desvían a la vez, con pocos comparables para confirmar un día compartido. Se mantiene como limitación hasta comprobar más casos regionales.

Las marcas de «clara» indican que la desviación queda respaldada por los datos revisados. Estas cifras describen la muestra y no se usan para estimar el `precision@100` del jurado. Se conservó intacta la entrega.

## Cierre pendiente

Validar la primera pasada, completar la segunda de forma independiente, contar los acuerdos y desacuerdos en las cuatro alertas compartidas y consolidar las categorías de las 20 alertas. Si de la revisión sale un cambio en el detector, medirlo en el banco antes de aplicarlo.
