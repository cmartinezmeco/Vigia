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

Ejecución de `vigia -c config/rbe.yaml detectar` con XGBoost sobre `main` en `e3cf5ca` (definición de 4 semanas, sin
banda de cambio mínimo, #127), el 26/11/2026: 6.010 alertas. Es la ejecución [T] del
[informe técnico](INFORME_TECNICO.md#anexo-a-ejecuciones-de-las-que-salen-las-cifras).

| Clasificación | Alertas |
|---|---:|
| Clara | 67 |
| Dudosa | 11 |
| Explicada por calendario | 0 |
| Día compartido | 0 |
| Canal pequeño | 1 |
| Problema de datos | 21 |
| Total | 100 |

| Canal | Clara | Dudosa | Problema de datos | Canal pequeño |
|---|---:|---:|---:|---:|
| Sala | 22 | 3 | 6 | 0 |
| Domicilio | 33 | 5 | 6 | 0 |
| Autoking | 12 | 3 | 9 | 1 |

- 95 caídas y 5 subidas. La referencia independiente confirma la desviación en 96 de las 100.
- Ninguna cae en día compartido ni en calendario.
- Lo que más pesa es el registro incompleto: con la definición actual, un día con 1 o 2 tickets es lo más extremo que
  puede haber y sube a lo alto.

## Patrones que se repiten

1. **Registro incompleto.** 21 alertas son posibles problemas de registro y 29 de las 100 tienen 2 tickets o menos en
   el día. Se mantienen, porque Operaciones tiene que saberlo, pero conviene que la explicación avise de que puede ser
   un problema de registro, o separarlas antes del orden. *Propuesta*: medir con `vigia banco` el efecto de no alertar
   días con muy pocos tickets en un canal que suele tener muchos.
2. **Empates en la puntuación.** 550 alertas tienen la misma puntuación que la del puesto 100 (99,99) o más, así que
   quién entra en las 100 primeras lo decide el desempate. *Propuesta*: desempatar por el tamaño de la desviación o
   por el impacto en euros. Cambia el orden de la entrega, así que antes hay que medirlo con `vigia banco`
   (precision@K).
3. **Mismo episodio, varias alertas.** Las 100 alertas son 90 episodios de 70 locales, y 68 tienen al lado algún día
   que se desvía en el mismo sentido. La entrega es por día y no se toca. Para Operaciones, la web ya las agrupa por
   episodio.
4. **Todo el local a la vez.** En 18 alertas los otros canales del local se desvían igual ese día: lo más probable es
   un cierre o una apertura parcial, no un problema del canal. *Propuesta*: que la explicación lo diga también cuando
   el resto del local cae sin llegar a alerta, sin cambiar la detección.
5. **Fechas que se repiten cada año.** En 8 alertas, la misma fecha de años anteriores ya se desvió en el mismo
   sentido (58 tienen fechas comparables). Apunta a eventos locales que no recoge el calendario. *Propuesta*: añadir a
   la explicación «también pasó en la misma fecha del año pasado» y no excluirlas hasta tener un calendario local más
   completo.

Ninguna propuesta se ha aplicado. Si alguna entra en el detector o en el orden de la entrega, se mide antes con `vigia banco`.

## Límites

- Las clases salen de reglas sobre los datos, no de confirmación en tienda: «clara» quiere decir que la desviación se sostiene frente a referencias independientes, no que se conozca la causa.
- Estas cifras describen las 100 primeras de esta ejecución y no estiman el `precision@100` del reto. Si cambian los umbrales o el modelo, cambian las 100 primeras y hay que repetir la revisión con el script.
