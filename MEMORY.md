# Estado del equipo

Tablero del equipo: qué estamos haciendo, qué hemos decidido y qué falta. Fechas en AAAA-MM-DD. Máximo ~80 líneas; lo viejo se resume.

## Ahora
- 2026-11-26: un solo informe técnico, `docs/INFORME_TECNICO.md` (fusiona el de RBE y `MODELO.md`; el prototipo sintético queda como anexo). Todas sus cifras salen de una ejecución de `e3cf5ca` (definición de #127): 6.010 alertas, sistema F1 1,000 frente a la definición, top 100 con 67 claras y 21 con registro incompleto. El README resume y enlaza (#99).
- 2026-11-26: un plan ya en la bandeja no se puede volver a aceptar (el detalle enseña «Plan en tu bandeja · ver tareas»); el deslizador de La red no cambia de largo al arrastrarlo; todas las barras de desplazamiento llevan el estilo de la del chat; «Días atípicos de hoy» pasa a «Alertas de hoy», más compacta.
- 2026-11-26: medimos cuánto antes avisa Vigía (#114): con el mismo número de avisos que una revisión semanal, avisa antes en más del 60 % de los cambios, una mediana de 3 a 9 días; una revisión semanal laxa avisa antes pero con 6,5 veces más avisos. Los euros, solo como mediana por local (están escalados). La zona pasa a moverse por la mediana de sus locales: un local solo ya no la mueve.
- 2026-11-26: el asistente responde sobre todo lo que enseña la app, con y sin IA: cambios de nivel, de tendencia y zonas, la red semana a semana (por comunidad, provincia, tipo de local o local), patrones y lo que más dinero mueve, días compartidos y tareas (el navegador las manda con la pregunta). Falta «cuánto antes avisa», cuando esté la #114 (#115, #116).
- 2026-11-26: Hoy deja de navegar por días: enseña el estado en el último día con datos y «Lo que se está moviendo ahora» (cambios de nivel, de tendencia y zonas abiertos, con su gráfico y su ficha); Alertas los lista igual. Los cambios de series sin datos recientes se cierran (#105).
- 2026-11-26: cuatro tipos de alerta para negocio en `tipos.py`: día atípico, cambio de nivel, cambio de tendencia y movimiento de zona, descontando la estacionalidad propia de cada local. Salen en `outputs/tipos_alerta.csv` con `vigia detectar`; `anomalias.csv` no cambia. Banco: 59 % de escalones y 37,5 % de rampas detectados; las rampas pequeñas se escapan (`docs/TIPOS_ALERTA.md`). Falta llevarlos a la app (#105) (#103).
- 2026-11-26: la app usa un solo motor (#104): `vigia detectar` deja en `outputs/rbe/` las mismas alertas de `anomalias.csv` y la API las lee; Hoy, Alertas y La red cuentan lo mismo y con el mismo porcentaje. Es análisis retrospectivo. «Abierta» es la que sigue el último día. `vigia hoy` queda para backtesting en `outputs/simulacion/`.
- 2026-11-26: corregimos el mapa de Hoy cuando falta el histórico: conservamos la red cargada en vez de mezclarla con los ejemplos del contrato. Las provincias sin datos comparables mantienen relleno neutro y contorno; para navegar por fechas hay que generar el histórico con `vigia hoy`.
- 2026-11-26: informe técnico con los datos de RBE en `docs/INFORME_TECNICO_RBE.md`: método y modelo, las tres formas de medir (modelo frente a la definición, banco y revisión del top 100), controles, limitaciones y cómo reproducirlo. Va aparte del README y de `INFORME_TECNICO.md` hasta unificarlos; si cambian los umbrales (#33), hay que repetir sus ejecuciones (#55).
- 2026-11-26: evaluamos el copiloto con 25 preguntas ficticias (#50). Registramos herramientas, cifras, negativas, tiempo y tokens. Los resultados y límites están en `docs/USO_RESPONSABLE_IA.md`.
- 2026-11-26: el copiloto responde con Claude Sonnet 5.5 de IndesIA en la web con los datos reales (16 de 16 respuestas de la IA, unos 3 s). Azure OpenAI también funciona con los despliegues `gpt-6.1-sol` y `gpt-6-luna`, pero es más lento (#19).
- 2026-11-26: notebook de Databricks listo: llama a `vigia detectar` y al validador del reto; en local sale el mismo `anomalias.csv` byte a byte (#51).
- 2026-11-26: Hoy enseña los patrones en varios locales (`grupos.py`): alertas parecidas en varios locales que destacan frente al azar (binomial), con locales y euros en conjunto, y al lado el ranking de lo que más dinero mueve hoy. No cambian la entrega (#73).
- 2026-11-26: el copiloto funciona con Claude de IndesIA. Hemos comprobado el chat por HTTP con una alerta inventada y el control de cifras (#19).
- 2026-11-26: la pestaña Histórico de Alertas enseña todas las alertas hasta el día simulado en una tabla paginada, con filtros, «solo las más importantes» y descarga en CSV; con `vigia servir` usa `/api/historico` (#45).
- 2026-11-26: la web servida carga datos por HTTP; la API consulta el histórico local de la simulación o los ejemplos del contrato (#40).
- 2026-11-26: la simulación diaria usa el histórico disponible al cierre y deja las tablas Parquet locales para la API (#39).
- 2026-11-26: para RBE, la prioridad del día combina impacto en euros, severidad y urgencia; la web muestra el desglose y conserva el orden del CSV de entrega (#37).
- 2026-11-26: revisadas las 100 primeras alertas con `scripts/revisar_alertas.py`: 87 claras, 10 dudosas y 3 con posible registro incompleto. Hay 249 empatadas en puntuación; proponemos desempatar por tamaño o impacto, midiéndolo antes con `vigia banco`. Falta la segunda revisión a mano de la muestra de 20 (#35).
- 2026-11-25: los umbrales de `reto.py` están en `config/rbe.yaml` y `vigia calibrar` los prueba con validación temporal. Propone ser más estrictos; no lo aplicamos hasta decidirlo, porque el banco premia avisar poco (`docs/CALIBRACION.md`, #33).
- 2026-11-25: herramientas de datos del chat en `herramientas.py`, probadas con los ejemplos; falta conectarlas al modelo (#48) y a los datos reales (#39, #40) (#47).
- 2026-11-25: la app queda en Burger King España (filtros, canales y nombres) y el mapa pasa a provincias con lista de locales, sin puntos: los datos no traen ciudad (#42 y #43).
- 2026-11-25: contrato de datos fijado en `contrato.py` y `docs/CONTRATO.md`, con ejemplos inventados en `tests/fixtures/`. `vigia hoy`, `entrega` y `banco` ya están en el CLI: cada uno lo completa su módulo (#27).
- 2026-11-25: calculamos el patrón diario de ventas y tickets y lo usamos para aplicar los mínimos y detectar días compartidos (#30 y #29).
- 2026-11-25: aislamos las salidas reales en `outputs/rbe/` y añadimos una comprobación de archivos preparados para commit (#28).
- 2026-11-25: front separado por vistas en `web/js` y `web/css`; el orden está en `montaje.py` y la guía de qué fichero tocar, en `docs/FRONT.md`.
- 2026-11-25: quitamos la barra vertical del pulso por país al ampliar celdas y suavizamos los cambios de mano del batido.
- 2026-11-25: cambiamos el icono del asistente por el robot que saluda y bebe un batido.
- 2026-11-18: prototipo Vigía funcionando sobre datos sintéticos (F1 por evento 0,76; detalle en `docs/INFORME_TECNICO.md`). Plantillas de PR e issues listas.
- 2026-11-25: los datos de RBE cargan con `config/rbe.yaml`: calendario por provincia, sin rellenar huecos con ceros (#26).

## En curso
| Qué | Quién | Issue / rama |
|---|---|---|
| Presentación de 4–5 minutos | djfuga | #56 · `docs/presentacion` |
| Un solo informe técnico y README con las mismas cifras | djfuga | #99 · `docs/informe-unico` |

## Decisiones
- 2026-11-25: antes de abrir un PR, revisar `main` y los PR abiertos: `git fetch`, `gh pr list` y `git log HEAD..origin/main`. Si hay algo nuevo, se trae a la rama (`git merge origin/main`), se resuelven los conflictos y se repiten las pruebas antes de subir. Si otro PR abierto toca los mismos ficheros, se avisa a su autor.
- 2026-11-18: desarrollo en GitHub; el viernes 27 se sube el código al GitLab de la plataforma.
- 2026-11-18: commits y títulos de PR en Conventional Commits en español; PR a `main` con plantilla y 1 aprobación; ramas `tipo/descripcion-breve`.
- 2026-11-18: sin reparto fijo de áreas; cada uno coge la issue que le toca a quien esté libre.

## Pendiente
- Ejecutar `notebooks/vigia_databricks.py` en la plataforma (en local da el mismo `anomalias.csv`; en Databricks, sin verificar).
- Pasar el código a GitLab antes del viernes 27 a las 10:00.

## Dudas para los mentores (día 25)
- Granularidad final de los datos (ticket o agregado, tramo horario) e histórico disponible.
- ¿Hay etiquetas de anomalías? ¿Marcan el día o el episodio completo? ¿Cómo se calcula el F1?
- Calendario: festivos, campañas, eventos locales; ¿por país o por provincia?
- Aperturas, cierres y reformas de restaurantes en el periodo.
- Qué variables podemos usar y qué está anonimizado.

## Errores a evitar
- Subir datos de RBE o salidas generadas con ellos (`data/rbe/` está en `.gitignore`; las capturas también cuentan).
- Dar una cifra en el pitch que no salga de una ejecución.
