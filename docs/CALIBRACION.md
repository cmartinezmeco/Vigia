# Calibración de umbrales

```bash
vigia calibrar            # unos 5 minutos; resultados en outputs/rbe/ (fuera de git)
```

Prueba 300 combinaciones de rareza, tamaño, día compartido y ventanas con el banco de pruebas, con varias semillas y
cantidades. La regla para elegir está en `calibrar.py` y **se fijó antes de ver resultados**. Los umbrales viven en el bloque `reto`
de `config/rbe.yaml`.

- Ajuste: 05/08/2023 a 31/03/2026. Validación: 01/04 a 31/08/2026, con otras semillas. Septiembre no se lee.
- Como mucho 25 alertas al día. Se elige una zona estable, no el máximo.

## Resultado del 26/11/2026

Con la definición de #127 (4 semanas, sin banda de cambio mínimo, días compartidos al 25 % y 5 %), sobre `e3cf5ca`. Es
la ejecución [C] del [informe técnico](INFORME_TECNICO.md#anexo-a-ejecuciones-de-las-que-salen-las-cifras).

| | F1 | Precisión | Recall | Alertas/día | Trampas con alerta |
|---|---|---|---|---|---|
| Ajuste, actual | 0,187 | 0,123 | 0,455 | 5,3 | 2,1 % |
| Ajuste, propuesta | 0,215 | 0,181 | 0,298 | 2,2 | 0,9 % |
| Validación, actual | 0,234 | 0,169 | 0,435 | 5,4 | 1,0 % |
| Validación, propuesta | 0,243 | 0,234 | 0,274 | 2,2 | 4,7 % |

Actual: rareza 4,0, compartido 25 % y 5 %. Propuesta: rareza 5,0, compartido 12,5 % y 2,5 %. La mejora en validación
(+0,009) supera el mínimo que fija la regla (0,005), así que la regla la adopta.

| Alertas/día en validación | Sala | Domicilio | Autoking |
|---|---|---|---|
| Actual | 2,8 | 1,3 | 1,3 |
| Propuesta | 1,1 | 0,5 | 0,6 |

## Por qué no se ha aplicado

La calibración propone esos umbrales. `config/rbe.yaml` conserva los valores de la fila «Actual».

- **El banco premia avisar poco.** Las anomalías reales sin etiquetar cuentan como fallos y son muchas más que las inyectadas, así
  que cualquier umbral más estricto gana precisión aunque deje de ver anomalías de verdad. El recall baja de 0,44 a 0,27
  y, en validación, las trampas con alerta suben del 1,0 % al 4,7 %.
- **El día compartido sale en el borde de la rejilla** (la mitad de lo actual): no sabemos si la zona es estable por ese lado.

Antes de aplicarla conviene mirar a mano una muestra de las alertas que se perderían (#35). Estos F1 sirven para comparar
variantes; no son un resultado.
