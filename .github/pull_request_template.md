## Qué cambia

<!-- Una o dos frases: qué hace este PR y por qué hace falta. -->

## Tipo de cambio

- [ ] Detección o priorización de alertas (`baseline`, `detect`, `prioritize`)
- [ ] Explicaciones o copiloto con IA (`explain`, `genai`)
- [ ] Aplicación web o visualización (`web`, `app`)
- [ ] Datos, configuración o umbrales (`config/`, `data/`)
- [ ] Documentación o informe técnico (`docs/`)
- [ ] Otro:

## Cómo se ha probado

- [ ] `pytest -q` pasa sin fallos
- [ ] `vigia generar` y `vigia ejecutar` terminan sin errores
- [ ] He abierto la web con `vigia servir` y revisado las vistas afectadas

## Efecto en las métricas

<!-- Rellena solo si tocas detección, priorización o umbrales.
     Copia los valores de outputs/metricas.txt antes y después del cambio. -->

| Métrica | Antes | Después |
|---|---|---|
| F1 global |  |  |
| Precisión |  |  |
| Recall |  |  |
| Precisión en el top-25 |  |  |

## Capturas

<!-- Si cambia algo visible en la web, añade una captura del antes y otra del después. -->

## Antes de pedir revisión

- [ ] El PR va contra `main` desde una rama propia
- [ ] He revisado `main` y los PR abiertos justo antes de subir: la rama está al día y las pruebas pasan
- [ ] No incluye claves de API, contraseñas ni datos reales de RBE
- [ ] Si cambian `outputs/` o `data/sintetico/`, es porque se han regenerado a propósito
- [ ] He actualizado la documentación si cambia cómo se usa o se configura algo

## Notas para quien revise

<!-- Dudas, partes en las que fijarse o decisiones que conviene comentar. -->
