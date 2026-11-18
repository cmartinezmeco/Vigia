<!-- Título del PR: [área] verbo + qué. Ej.: [deteccion] Añade cambio de pendiente por ventana -->

## Qué cambia

<!-- Dos o tres frases. Qué hace ahora Vigía que antes no hacía, o qué hace distinto. -->

Cierra #

## Área

- [ ] Datos / carga (`io.py`, `config/`)
- [ ] Patrón esperado (`baseline.py`)
- [ ] Detección (`detect.py`)
- [ ] Priorización (`prioritize.py`)
- [ ] Explicación / IA generativa (`explain.py`, `genai.py`)
- [ ] Front (`web.py`, `web/`, `app/`)
- [ ] Evaluación / calibración (`evaluate.py`, `calibrar.py`)
- [ ] Docs / pitch

## Cómo probarlo

```bash
vigia ejecutar          # o: vigia -c config/rbe.yaml ejecutar
pytest -q
```

<!-- Pasos extra si hacen falta: qué vista abrir, qué alerta mirar, qué comando lanzar. -->

## Efecto en las métricas

<!-- Obligatorio si tocas baseline, detección, priorización o umbrales. Copia de outputs/metricas.txt. -->

| Dataset | | Precisión | Cobertura | F1 | Precision@25 |
|---|---|---|---|---|---|
| sintético / RBE | antes | | | | |
| sintético / RBE | después | | | | |

## Capturas

<!-- Si cambia algo visible en la app o en los textos de las alertas. Antes / después. -->

## Checklist

- [ ] `pytest -q` pasa en local
- [ ] Umbrales y parámetros nuevos van en `config/*.yaml`, no en el código
- [ ] No se suben datos de RBE ni salidas generadas con ellos (`data/rbe/`, CSV de alertas reales, claves de API)
- [ ] Los textos que ve negocio están en lenguaje de negocio, sin jerga técnica
- [ ] README o `docs/` actualizados si cambia cómo se usa
- [ ] He pedido revisión a alguien del equipo
