# Revisión de las primeras alertas

Issue #35. `precision@100` es un criterio de desempate del reto: queremos saber si las 100 primeras alertas tienen sentido para Operaciones y qué errores se repiten. Aquí solo hay recuentos y conclusiones; las filas revisadas se quedan en local, en `outputs/rbe/`, que no se sube. La entrega no se ha tocado durante la revisión.

## Cómo se revisa

Cada alerta se contrasta con referencias que no usa el detector:

- **Referencia independiente**: la mediana del mismo día de la semana en las 8 semanas previas, sin festivos, vísperas, puentes ni fechas especiales de su provincia.
- **Otros canales del local** el mismo día y **días contiguos** (±2) del mismo canal.
- **Fechas comparables de años anteriores**: el mismo día de la semana 52 y 104 semanas antes, cuando hay histórico.
- **Calendario provincial, avisos de red** (días compartidos) y parte de los locales de la comunidad que se desvían a la vez.
- **Volumen esperado del canal**, tickets del día, ticket medio y cercanía a la apertura o el cierre del local.

Con eso, cada alerta cae en una de seis clases, en este orden: problema de datos, canal pequeño, día compartido, explicada por calendario, clara (la referencia independiente confirma la desviación y no se repite en años anteriores) y dudosa (el resto). Los umbrales están en el bloque `revision` de `config/default.yaml`. Para repetirla:

```bash
vigia -c config/rbe.yaml detectar
python scripts/revisar_alertas.py -c config/rbe.yaml
```

## Resultado: las 100 primeras

Ejecución de `vigia -c config/rbe.yaml detectar` con XGBoost sobre `main` en `28be6e4`: 6.244 alertas. Dos ejecuciones seguidas dan las mismas 100 primeras en el mismo orden.

| Clasificación | Alertas |
|---|---:|
| Clara | 87 |
| Dudosa | 10 |
| Explicada por calendario | 0 |
| Día compartido | 0 |
| Canal pequeño | 0 |
| Problema de datos | 3 |
| Total | 100 |

| Canal | Clara | Dudosa | Problema de datos |
|---|---:|---:|---:|
| Sala | 38 | 2 | 1 |
| Domicilio | 32 | 7 | 2 |
| Autoking | 17 | 1 | 0 |

- 79 caídas y 21 subidas. La referencia independiente confirma la desviación en 99 de las 100.
- Ninguna cae en día compartido, calendario ni canal pequeño: los filtros que ya aplica el detector funcionan en la cabeza del ranking.
- Domicilio concentra 7 de las 10 dudosas.

## Patrones que se repiten

1. **Empates en la puntuación.** 249 alertas tienen la misma puntuación que la del puesto 100 o más, así que quién entra en las 100 primeras lo decide el desempate. Caídas de casi el 100 % quedan por detrás de caídas del 50-60 %. *Propuesta*: desempatar por el tamaño de la desviación o por el impacto en euros. Cambia el orden de la entrega, así que antes hay que medirlo con `vigia banco` (precision@K).
2. **Mismo episodio, varias alertas.** Las 100 alertas son 86 episodios de 76 locales, y 78 tienen al lado algún día que se desvía en el mismo sentido. La entrega es por día y no se toca. Para Operaciones, la web ya las agrupa por episodio.
3. **Todo el local a la vez.** En 23 alertas los otros canales del local se desvían igual ese día: lo más probable es un cierre o una apertura parcial, no un problema del canal. La explicación ya nombra los otros canales cuando también tienen alerta (12 de las 23). *Propuesta*: que lo diga también cuando el resto del local cae sin llegar a alerta, sin cambiar la detección.
4. **Fechas que se repiten cada año.** En 9 alertas, la misma fecha de años anteriores ya se desvió en el mismo sentido (67 tienen fechas comparables). Apunta a eventos locales que no recoge el calendario. Es lo mismo que vimos en la primera pasada. *Propuesta*: añadir a la explicación «también pasó en la misma fecha del año pasado» y no excluirlas hasta tener un calendario local más completo. De momento, limitación.
5. **Registro incompleto.** 3 alertas tienen 1 ticket en el día con un día sin registro al lado: puede ser un cierre o datos que faltan. 8 de las 100 tienen 2 tickets o menos. Se mantienen, porque Operaciones tiene que saberlo, pero la explicación debería avisar de que puede ser un problema de registro.

Ninguna propuesta se ha aplicado. Si alguna entra en el detector o en el orden de la entrega, se mide antes con `vigia banco`.

## Primera pasada (manual, preliminar)

Antes del contraste anterior hicimos una revisión a mano de una muestra de 20 alertas, una cada cinco puestos, sobre la ejecución de `f764214`. Cada persona revisaba 12, con 4 en común. Se completaron 12: 8 claras y 4 dudosas. Tres de las dudosas se repetían en fechas comparables de años anteriores (el patrón 4). En la cuarta, varios locales de la misma comunidad se desviaban a la vez, con pocos comparables para confirmar un día compartido.

El [PR #86](https://github.com/cmartinezmeco/Restaurant-Brands-Europe/pull/86) cerró la #35 tras incorporar la clasificación por script de las 100 primeras. El PR dejó pendiente la segunda revisión manual de la muestra de 20 y el recuento de acuerdos en las cuatro alertas compartidas.

## Límites

- Las clases salen de reglas sobre los datos, no de confirmación en tienda: «clara» quiere decir que la desviación se sostiene frente a referencias independientes, no que se conozca la causa.
- Estas cifras describen las 100 primeras de esta ejecución y no estiman el `precision@100` del reto. Si cambian los umbrales o el modelo, cambian las 100 primeras y hay que repetir la revisión con el script.
