# Arquitectura

## Flujo

```mermaid
flowchart TD
    V[ventas<br/>restaurante · fecha · canal] --> IO
    C[calendario<br/>festivos, campañas, eventos] --> IO
    R[restaurantes<br/>marca, país, zona, apertura] --> IO
    IO["1 · Preparar datos — io.py<br/>mapeo de columnas, agregación de tickets, panel fechas × series"] --> BL
    BL["2 · Patrón esperado — baseline.py<br/>lo habitual del local − calendario − comparables → rareza"] --> DT
    DT["3 · Detectar — detect.py<br/>día atípico · cambio de nivel · cambio de tendencia · mercado<br/>+ Isolation Forest como segunda opinión"] --> PR
    PR["4 · Priorizar — prioritize.py<br/>impacto € × severidad × persistencia · agrupación · confianza"] --> EX
    EX["5 · Explicar — explain.py<br/>título, explicación, qué revisar, ficha de hechos"] --> T[alertas.csv]
    EX --> P["vigia_app.html — web.py<br/>aplicación en un solo fichero"]
    EX --> A["vigia servir — web.py<br/>misma aplicación + API del copilot"]
    EX --> G["copilot — genai.py<br/>IA generativa con control de cifras"]
    PR --> E["evaluate.py · calibrar.py<br/>F1, top-K, anticipación"]
    G --> A
```

## Principios

1. **El esperado primero.** Toda la inteligencia está en calcular bien lo habitual; el detector es una comparación.
2. **Causal.** Para el día *t* solo se usa el pasado. Sirve igual para backtesting que para ejecutar cada mañana.
3. **Un episodio, una alerta.** Restaurante, canal, tipo y rango de fechas. Canales agrupados bajo el restaurante cuando procede.
4. **Explicable por construcción.** Cada número que ve negocio sale de una resta: real menos habitual.
5. **La IA no calcula.** Redacta sobre hechos cerrados y pasa un control de cifras.
6. **Configuración fuera del código.** Umbrales y pesos en `config/default.yaml`; un YAML adicional solo con lo que cambia.

## Modelo de datos

Esquema canónico (el único que conoce el código; el mapeo desde el dataset real está en `datos.columnas`):

| Tabla | Columnas |
|---|---|
| `ventas` | restaurante_id, fecha, canal, ventas, tickets |
| `restaurantes` | restaurante_id, nombre, marca, pais, provincia, zona, tipologia, fecha_apertura, fecha_cierre |
| `calendario` | fecha, pais, [marca], festivo, no_lectivo, evento, campania, [nombre_festivo, nombre_campania] |
| `etiquetas` (opcional) | evento_id, restaurante_id, pais, canal, tipo, fecha_inicio, fecha_fin |

En memoria, `Panel` guarda matrices fechas × series (una serie = restaurante × canal, más el total del restaurante).
Trabajar con matrices hace que todo el cálculo del esperado sea vectorial: 209 series y 728 días se ajustan en pocos segundos.

## Tabla de alertas (salida)

`alerta_id, prioridad, score, restaurante_id, restaurante, marca, pais, provincia, zona, canal, metrica, tipo_alerta,
tipo_negocio, direccion, fecha_inicio, fecha_fin, fecha_deteccion, dias, estado, real_eur, esperado_eur,
desviacion_pct, impacto_eur, desviacion_actual_pct, impacto_proyectado_4s_eur, palanca, tickets_pct, ticket_medio_pct,
comparables_pct, calendario, confianza, confianza_motivo, severidad, persistencia, rareza, alertas_previas_12m,
canales_afectados, agrupada_en, titulo, explicacion, recomendacion`

Cubre lo que pide el enunciado: restaurante, fecha o tramo, canal, métrica, tipo de alerta, puntuación, impacto
estimado, explicación breve y recomendación de revisión.

## Módulos

| Módulo | Responsabilidad | Entradas → salidas |
|---|---|---|
| `config.py` | Carga y fusión de YAML | ruta → `Cfg` |
| `synth.py` | Datos sintéticos con etiquetas | parámetros → CSV |
| `io.py` | Carga, mapeo, agregación de tickets, panel | CSV o Parquet → `Panel` |
| `baseline.py` | Esperado y rareza | `Panel` → `Ajuste` |
| `detect.py` | Episodios; Isolation Forest | `Ajuste` → episodios |
| `prioritize.py` | Impacto, palanca, contexto, agrupación, prioridad, confianza | episodios → alertas |
| `explain.py` | Texto de negocio y ficha de hechos | alertas → alertas anotadas |
| `genai.py` | Proveedor de IA, control de cifras, selección por pregunta | pregunta + alertas → respuesta |
| `evaluate.py` | Emparejamiento con etiquetas y métricas | alertas + etiquetas → métricas |
| `calibrar.py` | Rejilla de umbrales con validación temporal | datos + etiquetas → YAML |
| `web.py`, `web/` | Aplicación web: datos para la interfaz, ensamblado en un HTML y servidor con la API del copilot | `Resultado` → HTML, HTTP |
| `pipeline.py`, `cli.py` | Orquestación y comandos | configuración → salidas |

## Decisiones y alternativas descartadas

| Decisión | Alternativa | Por qué |
|---|---|---|
| Mediana de mismos días de la semana | STL o Prophet por serie | Igual de robusta, causal por construcción, sin ajuste por serie y explicable en una frase |
| Dos referencias (rápida y lenta) | Una sola | La rápida ve el día raro; la lenta mantiene visible el cambio sostenido |
| Mediana de comparables con umbral suave | Restar siempre la mediana del grupo | En grupos pequeños la mediana diaria es ruido; sin umbral se multiplicaban las falsas alarmas |
| CUSUM con persistencia | Detección de rupturas fuera de línea (PELT) | CUSUM funciona en línea y da la fecha de inicio; PELT necesita ver el futuro |
| Isolation Forest como segunda opinión | Como detector principal | No distingue festivo de avería ni ve derivas lentas |
| Plantillas + IA acotada | IA que explica directamente los datos | Las cifras deben ser exactas y auditables |
| Episodios | Una fila por día anómalo | Negocio revisa problemas, no filas |
