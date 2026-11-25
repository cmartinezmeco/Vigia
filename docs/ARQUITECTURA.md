# Arquitectura

## Mapa de la solución

### Qué se ofrece

| Para quién | Qué recibe |
|---|---|
| El jurado y los sistemas de RBE | `anomalias.csv`: una fila por restaurante, canal y día, con la caída o subida y su puntuación |
| Operaciones y BI | Tabla de alertas con impacto en euros, urgencia, explicación breve y recomendación de revisión, del día y del histórico |
| Responsables de zona y dirección | Aplicación web: «Hoy» como centro de mando, histórico, detalle de cada alerta y la red por marca y región |
| Cualquiera que pregunte | Asistente que consulta los datos con herramientas propias y responde en lenguaje de negocio |

Vigía trabaja como si fuera cada mañana: para el día analizado solo usa lo anterior y nunca mira el futuro.

### Arquitectura destino

```mermaid
flowchart LR
    D["Datos de RBE<br/>ventas · restaurantes · calendario"] --> M["Motor diario (Python)<br/>lo esperado → detectar → priorizar → explicar"]
    M --> CSV["anomalias.csv<br/>tabla de alertas"]
    M --> API["API<br/>estado · día · histórico · serie · restaurante"]
    API --> WEB["App web<br/>Hoy · Histórico · Detalle · La red"]
    WEB <--> CHAT["Asistente<br/>herramientas de datos"]
    CHAT <--> IA["Azure OpenAI<br/>entiende y redacta"]
    CHAT --> CTRL["Control de cifras<br/>contra lo que dio el motor"]
    WEB --> FB["Valoraciones<br/>útil o no, qué se hizo"]
    FB --> M
```

- **Dónde corre:** en local para el reto; en producción, un servidor pequeño o un trabajo diario en Databricks
  dentro de la suscripción de RBE.
- **Qué sale hacia la IA:** solo la pregunta y las fichas o resultados de herramientas que hacen falta, nunca la
  tabla de ventas.
- **Quién hace qué:** la IA entiende la pregunta y redacta; las reglas y la estadística calculan, detectan, ordenan
  y comprueban cifras; una persona decide si la alerta es real y qué hacer. Detalle, gobierno del dato, costes y
  plan de adopción en [`PRODUCCION_Y_COSTES.md`](PRODUCCION_Y_COSTES.md).

### Siguientes pasos

1. **Piloto con 20 locales**, cuatro semanas en sombra y ocho con acción, midiendo la precisión con las valoraciones.
2. **Ejecución diaria automática** en la suscripción de RBE, con alertas y registros guardados y permisos por papel.
3. **Medir los tokens reales** del asistente y sustituir los supuestos de coste.
4. **Ampliar a 541 y a 1.300 restaurantes:** calendario por provincia y país, canales de cada marca y una
   calibración por marca.
5. **Más adelante y fuera del reto:** avisos en Teams o Power BI y contexto externo como la meteorología.

## Cómo está hecho hoy

El resto del documento describe el código actual de `main`.

### Flujo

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

### Principios

1. **El esperado primero.** Toda la inteligencia está en calcular bien lo habitual; el detector es una comparación.
2. **Causal.** Para el día *t* solo se usa el pasado. Sirve igual para backtesting que para ejecutar cada mañana.
3. **Un episodio, una alerta.** Restaurante, canal, tipo y rango de fechas. Canales agrupados bajo el restaurante cuando procede.
4. **Explicable por construcción.** Cada número que ve negocio sale de una resta: real menos habitual.
5. **La IA no calcula.** Redacta sobre hechos cerrados y pasa un control de cifras.
6. **Configuración fuera del código.** Umbrales y pesos en `config/default.yaml`; un YAML adicional solo con lo que cambia.

### Modelo de datos

Esquema canónico (el único que conoce el código; el mapeo desde el dataset real está en `datos.columnas`):

| Tabla | Columnas |
|---|---|
| `ventas` | restaurante_id, fecha, canal, ventas, tickets |
| `restaurantes` | restaurante_id, nombre, marca, pais, provincia, zona, tipologia, fecha_apertura, fecha_cierre |
| `calendario` | fecha, pais, [marca], festivo, no_lectivo, evento, campania, [nombre_festivo, nombre_campania] |
| `etiquetas` (opcional) | evento_id, restaurante_id, pais, canal, tipo, fecha_inicio, fecha_fin |

En memoria, `Panel` guarda matrices fechas × series (una serie = restaurante × canal, más el total del restaurante).
Trabajar con matrices hace que todo el cálculo del esperado sea vectorial: 209 series y 728 días se ajustan en pocos segundos.

### Tabla de alertas (salida)

`alerta_id, prioridad, score, restaurante_id, restaurante, marca, pais, provincia, zona, canal, metrica, tipo_alerta,
tipo_negocio, direccion, fecha_inicio, fecha_fin, fecha_deteccion, dias, estado, real_eur, esperado_eur,
desviacion_pct, impacto_eur, desviacion_actual_pct, impacto_proyectado_4s_eur, palanca, tickets_pct, ticket_medio_pct,
comparables_pct, calendario, confianza, confianza_motivo, severidad, persistencia, rareza, alertas_previas_12m,
canales_afectados, agrupada_en, titulo, explicacion, recomendacion`

Cubre lo que pide el enunciado: restaurante, fecha o tramo, canal, métrica, tipo de alerta, puntuación, impacto
estimado, explicación breve y recomendación de revisión.

### Módulos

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

### Decisiones y alternativas descartadas

| Decisión | Alternativa | Por qué |
|---|---|---|
| Mediana de mismos días de la semana | STL o Prophet por serie | Igual de robusta, causal por construcción, sin ajuste por serie y explicable en una frase |
| Dos referencias (rápida y lenta) | Una sola | La rápida ve el día raro; la lenta mantiene visible el cambio sostenido |
| Mediana de comparables con umbral suave | Restar siempre la mediana del grupo | En grupos pequeños la mediana diaria es ruido; sin umbral se multiplicaban las falsas alarmas |
| CUSUM con persistencia | Detección de rupturas fuera de línea (PELT) | CUSUM funciona en línea y da la fecha de inicio; PELT necesita ver el futuro |
| Isolation Forest como segunda opinión | Como detector principal | No distingue festivo de avería ni ve derivas lentas |
| Plantillas + IA acotada | IA que explica directamente los datos | Las cifras deben ser exactas y auditables |
| Episodios | Una fila por día anómalo | Negocio revisa problemas, no filas |
