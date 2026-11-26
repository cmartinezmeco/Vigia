# Arquitectura

## Mapa de la solución

### Qué se ofrece

| Para quién | Qué recibe |
|---|---|
| RBE y sus sistemas | `anomalias.csv`: una fila por restaurante, canal y día, con la caída o subida y su puntuación |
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
3. **Medir el consumo en el piloto.** El [banco ficticio del chatbot](USO_RESPONSABLE_IA.md) ya registra tokens por proveedor. El piloto permitirá medir el volumen de uso y presupuestar con la tarifa del despliegue elegido.
4. **Ampliar a 541 y a 1.300 restaurantes:** calendario por provincia y país, canales de cada marca y una
   calibración por marca.
5. **Más adelante y fuera del reto:** avisos en Teams o Power BI y contexto externo como la meteorología.

## Cómo está hecho hoy

`vigia detectar` lee los CSV del reto de Burger King España y genera la entrega y las salidas de la aplicación.

```mermaid
flowchart TD
    CSV["Ventas y tickets diarios · maestro · calendario provincial"] --> P["io.py · panel de restaurante, canal y día"]
    P --> B["Patrón esperado y exclusiones"]
    B --> R["reto.py · definición de anomalía diaria, XGBoost y filtro de eventos generales"]
    R --> E["anomalias.csv · una fila por restaurante, canal y día"]
    R --> A["avisos_red.csv · eventos generales"]
    B --> T["tipos.py · cambios de nivel, tendencia y movimientos de zona"]
    R --> S["salida_app.py · histórico de alertas y series en Parquet"]
    T --> S
    R --> W["vigia_app.html · versión autónoma"]
    T --> W
    S --> API["web.py y api.py · interfaz y API local"]
    API --> C["chat.py y herramientas.py · consultas con control de cifras"]
    C <--> G["genai.py · proveedor configurado"]
```

- La **entrega** identifica cada anomalía por restaurante, canal y día. Véanse el [modelo](INFORME_TECNICO.md#22-el-modelo-de-la-entrega-xgboost) y el [contrato de la entrega](CONTRATO.md#anomaliascsv).
- Los **avisos de red** recogen eventos generales. Los cambios de nivel, tendencia y zona se publican en `tipos_alerta.csv` y aportan contexto operativo a la web. [Tipos de alerta](TIPOS_ALERTA.md)
- **Hoy e Histórico** leen las salidas de detección. `vigia hoy` genera por separado la simulación retrospectiva al cierre de cada día, en `outputs/simulacion/`.
- El **chat** consulta herramientas que calculan los resultados. El modelo redacta y el servidor comprueba cifras e identificadores. La versión autónoma usa respuestas preparadas en el navegador. [Uso responsable del chatbot](USO_RESPONSABLE_IA.md)
- **Evaluación y calibración** tienen comandos propios y documentan qué se mide con la definición, con anomalías inyectadas o con revisión de alertas. [Informe técnico](INFORME_TECNICO.md)

El [informe del prototipo sintético](INFORME_TECNICO.md) conserva el diseño anterior por episodios y las decisiones de sus experimentos.
