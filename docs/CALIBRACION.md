# Calibración de umbrales

```bash
vigia calibrar            # unos 5 minutos; resultados en outputs/rbe/ (fuera de git)
```

Prueba 300 combinaciones de rareza, tamaño, día compartido y ventanas con el banco de pruebas, con varias semillas y
cantidades. La regla para elegir está en `calibrar.py` y **se fijó antes de ver resultados**. Los umbrales viven en el bloque `reto`
de `config/rbe.yaml`.

- Ajuste: 05/08/2023 a 31/03/2026. Validación: 01/04 a 31/08/2026, con otras semillas. Septiembre no se lee.
- Como mucho 25 alertas al día. Se elige una zona estable, no el máximo.

## Resultado del 25/11/2026

| | F1 | Precisión | Recall | Alertas/día | Trampas con alerta |
|---|---|---|---|---|---|
| Ajuste, actual | 0,190 | 0,126 | 0,460 | 5,2 | 2,5 % |
| Ajuste, propuesta | 0,215 | 0,164 | 0,354 | 3,0 | 1,2 % |
| Validación, actual | 0,239 | 0,172 | 0,451 | 5,4 | 5,4 % |
| Validación, propuesta | 0,264 | 0,222 | 0,365 | 3,2 | 1,2 % |

Actual: rareza 4,0, banda 0,5, compartido 20 % y 4 %. Propuesta: rareza 4,5, banda 0,5, compartido 10 % y 2 %.

| Alertas/día en validación | Sala | Domicilio | Autoking |
|---|---|---|---|
| Actual | 2,4 | 1,5 | 1,5 |
| Propuesta | 1,4 | 0,9 | 0,9 |

## Por qué no se ha aplicado

La regla adopta la propuesta, pero **la configuración sigue igual hasta que el equipo decida**:

- **El banco premia avisar poco.** Las anomalías reales sin etiquetar cuentan como fallos y son muchas más que las inyectadas, así
  que cualquier umbral más estricto gana precisión aunque deje de ver anomalías de verdad. El recall baja de 0,45 a 0,37.
- **El día compartido sale en el borde de la rejilla** (la mitad de lo actual): no sabemos si la zona es estable por ese lado.

Antes de aplicarla conviene mirar a mano una muestra de las alertas que se perderían (#35). Estos F1 sirven para comparar
variantes; no predicen el del jurado.
