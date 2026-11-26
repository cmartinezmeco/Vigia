# El front

## Qué es

La interfaz usa HTML, CSS y JavaScript propios. Puede abrirse como fichero autónomo o desde el servidor local de Vigía.

| | Abrir `outputs/vigia_app.html` | `vigia servir` |
|---|---|---|
| Qué necesita | Un navegador | Python con las dependencias de Vigía y las salidas de `vigia detectar` |
| Datos | Los que incluye el fichero generado | `/api/interfaz` para cargar la app y la API para consultar las salidas locales |
| Asistente | Respuestas preparadas en el navegador | Herramientas del servidor. El modelo configurado redacta y el chat comprueba las cifras. También puede responder con plantillas |
| Explicación de cada alerta | La que genera el detector | Las alertas del contrato traen su explicación. El detalle de una alerta de la interfaz puede pedir una reformulación con `/api/explicar` |
| Valoraciones | Se quedan en el navegador | Se guardan también en CSV locales mediante `/api/feedback` o `/api/interfaz/feedback` |

## El estilo: Retrofuturo

Una oficina de los 70: consolas crema, pantallas de fósforo ámbar y, de fondo, un techo de lámparas redondas y la línea
temporal en tres bandas.

- **Color.** Acento naranja (`--ac`: `#E2561B` en claro, `#F2762B` en oscuro) y mostaza. **Rojo para lo que cae y verde
  para lo que sube**, también dentro de las pantallas; nada de azul ni turquesa.
- **Pantallas.** El mapa y los gráficos son oscuros en los dos modos y redefinen sus propias variables de color; los
  números de los ejes y la línea de lo habitual van en crema.
- **Tipografía.** Barlow Condensed en rótulos, Vigia Mono en etiquetas y textos de pantalla, Funnel Sans en el resto
  (licencia OFL), incrustadas en el fichero.
- **Formas.** Círculos donde ayudan a leer: cifras en arcos, el dial del simulador, los anillos de tareas y de prioridad.
  Las cartas del briefing llevan las cuatro esquinas redondeadas y la franja de tres colores a la izquierda.
- **Arranque.** El tema se aplica antes del primer pintado, para que no parpadee otro color al abrir.
- **El mapa manda.** En la portada es la ventana más grande.
- **Navegación.** Un riel vertical de secciones a la izquierda que se despliega al pasar el ratón; en móvil pasa a
  ser una barra de pestañas abajo. Los filtros se abren desde «Filtros» en Alertas y la búsqueda en lenguaje
  natural, desde el asistente.
- **Claro y oscuro**, con colores propios para cada modo.
- **Logo: el catalejo.** Un catalejo en 3D (tramos vistos en perspectiva, `LOGO` en `js/logo.js`; prototipo en
  `prototipos/logo/catalejo-clasico.html`). Fijo en el riel y en el favicon. Al abrir la app, la primera vez en cada
  sesión, corre una vez: gira hacia nosotros, nos acercamos al ocular y su aro se convierte en el visor con la línea
  de ventas y el pico. Se salta con un clic o Esc y no aparece con «reducir movimiento».

## Vistas

- **Hoy.** El estado de la red **ahora**: siempre el último día con datos, sin navegar por días; el histórico se
  consulta en Alertas → Histórico. Arriba hay dos accesos directos con los recuentos de cambios sostenidos abiertos y
  de días atípicos del último día. El mapa de la red permite acercarse a los locales al pulsar una región. Los
  arcos muestran las cifras por tipo: zonas que se mueven, tendencias y cambios de nivel abiertos, días atípicos de hoy y
  restaurantes revisados. Debajo, **«Lo que se está moviendo ahora»** (`ahora.js`): los cambios de nivel, de
  tendencia y los movimientos de zona abiertos (`tipos.py`, [`TIPOS_ALERTA.md`](TIPOS_ALERTA.md)), filtrables por
  tipo. Cada tarjeta lleva desde cuándo, cuántos días, los euros acumulados y su gráfico con el tramo del cambio
  (local: ventas en media de 7 días frente a lo habitual; zona: la comunidad semana a semana). Al pulsarla se abre
  su ficha con qué pasa, «¿Y sin Vigía?» (cuándo lo habría visto una revisión semanal con los mismos avisos al año y
  cuántos días antes avisó Vigía, `ventaja.py`), qué conviene revisar y qué significa el tipo. Los cambios de un local dentro de un
  movimiento de su comunidad no se cuentan aparte. Después, el briefing en baraja (una carta por día atípico,
  con su gráfico y el plan de la IA para aceptarlo), la red semana a semana, el simulador «¿y si no hacemos
  nada?», la bandeja de tareas y el pulso por comunidad.
  Encima de «Alertas de hoy» (los días atípicos del día), los **patrones en varios locales** (`grupos.py`), caídas o subidas: una tarjeta corta por
  patrón con en cuántos locales y cuánto dinero en conjunto, el % medio y los días. Al desplegarla, sus locales con lo
  de cada uno en el patrón (cada uno abre su detalle) y qué conviene revisar, como hipótesis. A la derecha, en una
  pantalla de fósforo, «Mayor impacto en ventas»: patrones y alertas sueltas en barras del mismo eje, con el periodo junto a cada importe.
- **Alertas.** Arriba, sin filtros, los cambios y zonas abiertos (las mismas tarjetas y el mismo recuento que en
  Hoy). Después, los días atípicos en tarjetas con su anillo de prioridad, abiertos primero. Filtros por estado,
  comunidad, provincia, canal, prioridad, caída o subida, tamaño, tipo de local y ubicación, o escribiendo al asistente
  como se habla («Madrid que caen»). Las opciones salen de los datos. La pestaña **Histórico** muestra las alertas en
  una tabla paginada con prioridad, restaurante, fecha, canal, tipo, desviación con su métrica, impacto en ventas y
  explicación breve. La recomendación se consulta en la ficha. Hay filtros por fechas, comunidad, provincia y canal, búsqueda por identificador, interruptor «Solo las
  más importantes» (prioridad alta), orden por prioridad, impacto, score o fecha y descarga de lo filtrado en CSV, que
  se genera en el navegador. Con `vigia servir` consulta `/api/historico` y llega a todas las alertas hasta el día
  simulado; abierta como fichero, usa las que lleva la app. Nunca enseña fechas posteriores al día simulado. Una
  fila abre el detalle con la serie de `/api/serie` cuando se sirve la app. El CSV conserva el score y la recomendación.
- **La red.** Mapa con rebobinar (reproduce día a día qué alertas habría tenido abiertas Vigía), cada tipo de local frente
  a lo habitual y la matriz semana a semana por niveles: comunidad → provincia → local.
- **Tareas.** Los pasos de los planes aceptados, de «Pendiente» a «En curso» y «Hecho».
- **Ajustes y ayuda.** Tema, sonido, pesos de la prioridad y una guía rápida.
- **Detalle de una alerta.** Ventana grande con un índice lateral numerado y cada apartado en su tarjeta: resumen,
  ventas frente a lo habitual, qué hacer, por qué no es ruido, prioridad (con los pesos ajustables), impacto, pregunta
  a la IA y fuentes de cada cifra. Al final, la valoración. En móvil ocupa la pantalla entera y el índice se oculta.

## Reglas de diseño

Aprendidas a base de iterar; conviene no romperlas:

- **Nada borroso.** Ni `filter: blur`, ni giros 3D, ni `translate(-50%)` (medios píxeles) sobre texto en reposo, ni
  escalar texto con `transform`.
- **Fluidez.** Sin `backdrop-filter` en superficies grandes ni en muchas a la vez (las consolas son opacas); nada de variables CSS en `:root` que cambien con el ratón; animar solo `transform` y `opacity`.
- **Repintar no anima.** Al filtrar o repintar una vista no se repite su animación de entrada.
- **Menús rectangulares** y con `overflow: hidden`, para que nada se salga.
- **Nombres de clase propios.** Los gráficos usan `.activo` en `.graf`; no se reutilizan nombres genéricos para otras cosas.
- **Cifras y unidades juntas.** «14,9 %» o «−32 k€» nunca se parten entre dos líneas.
- **«Reducir movimiento»** apaga las barajas, el fondo animado y las entradas.

## Cómo está construido

```
src/vigia/web.py                 datos_app() arma el JSON completo; datos_front() lo compacta para la interfaz;
                                 crear_servidor() expone la API
src/vigia/montaje.py             construir_html() junta plantilla, estilos, lógica y datos en un fichero; aquí está el
                                 orden de las partes
src/vigia/web/app.html           estructura: fondo, riel, escena, filtros, detalle
src/vigia/web/js/                lógica, un fichero por vista; nucleo y datos primero, arranque el último
src/vigia/web/css/               estilos por capas, un fichero por vista
src/vigia/web/i18n.js            idiomas
src/vigia/web/*.woff2             tipografías Funnel, Barlow Condensed y Vigia Mono (OFL)
src/vigia/web/mapa.json          contornos de países (Natural Earth, dominio público, vía world-atlas)
src/vigia/geo.py                 coordenadas aproximadas de provincias; si el maestro trae lat y lon, se usan esas
```

### Qué fichero tocar

| Quiero cambiar | JS (`web/js/`) | CSS (`web/css/`) |
|---|---|---|
| Formato, estado común, tema, avisos | `nucleo.js` | `base.css`, `avisos.css` |
| Datos derivados y llamadas al servidor | `datos.js` | |
| Iconos, gráficos, anillos | `componentes.js` | `base.css` |
| Filtros y barra de búsqueda | `filtros.js` | `filtros.css` |
| Mapa | `mapa.js` | `mapa.css` |
| Hoy | `hoy.js` | `hoy.css` |
| Lo que se está moviendo ahora (Hoy y Alertas) y la ficha de un cambio | `ahora.js` | `ahora.css` |
| Patrones en varios locales (en Hoy) | `grupos.js` | `grupos.css` |
| Alertas | `historico.js` | `historico.css` |
| La red | `red.js` | `red.css`, `matriz.css` |
| Detalle de una alerta | `detalle.js` | `detalle-base.css`, `detalle.css` |
| Tareas | `tareas.js` | `tareas.css` |
| Asistente | `chat.js` | `chat-base.css`, `chat.css` |
| Ajustes | `ajustes.js` | `ajustes.css` |
| Logo, fondo y arranque | `logo.js`, `arranque.js` | `arranque.css` |
| Riel, móvil, piezas sueltas y estilo Retrofuturo | `arranque.js` | `cristal.css`, `movil.css`, `extras.css`, `retro.css`, `retro-cierre.css` |

- Todo acaba en un único `<script>` y un único `<style>`: los nombres son compartidos entre ficheros.
- Un fichero nuevo se añade a la lista de `montaje.py`; si falta, falla `tests/test_montaje.py`.
- El orden del CSS decide qué regla manda. `retro.css` y `chat.css` van después de las vistas y pueden ganarles.
- Cada vista toca solo sus ficheros. Lo de `movil.css`, `extras.css` y `retro.css` es común: se avisa antes de cambiarlo.

La app servida se carga desde `GET /api/interfaz` y lee su estado en `GET /api/interfaz/estado`. El contrato de datos
expone `GET /api/estado`, las consultas del histórico y `POST /api/copilot` y `POST /api/feedback`.
Con el histórico disponible, el chat usa `/api/copilot`. La interfaz también tiene `/api/interfaz/copilot` y
`/api/explicar` para redactar a partir de las alertas que lleva la app.
Las valoraciones se guardan como `util`, `conocida` y `ruido`. [Contrato y rutas de la API](CONTRATO.md#api)

Los códigos de los datos se traducen en `js/datos.js` (lugares, canales, tipo de local, tamaño y ubicación); sin dato,
«Sin ubicación». La interfaz está solo en español: el selector de idioma aparece si `IDIOMAS` (`i18n.js`) tiene más de uno.

El mapa pinta las provincias de España (Canarias, en un recuadro): el color es su desviación y el número, sus locales con
alerta. Al pulsar una, sus locales salen en una lista agrupada por ubicación. No hay un punto por local porque los datos
solo dicen la provincia. Los que no la tienen quedan fuera del mapa, pero siguen en la tabla y en las alertas. Los contornos
(`provincias.json`, es-atlas, MIT, con datos del IGN, CC BY 4.0) se generan con `scripts/mapa_provincias.py`.
La interfaz lleva las 40 alertas más prioritarias con medio año de
serie; el fichero pesa unos 0,5 MB con 48 restaurantes. Con más datos se recorta el histórico embebido
(`PUNTOS_MAX` en `web.py`).

## Pruebas

`tests/test_e2e.py` (Playwright) recorre Hoy, Alertas, La red, Tareas, Ajustes y el detalle de una alerta a 1440,
1024 y 390 px, en claro y oscuro, y comprueba que no hay errores de consola ni nada que se salga de la pantalla.
Además hace un recorrido de uso (mapa, briefing, filtros, búsqueda desde el asistente, detalle, plan, tareas,
rebobinar, tema y asistente) y prueba `vigia servir` con una IA simulada: el asistente y la explicación llegan del
servidor y la valoración acaba en `feedback.csv`.

`scripts/capturas.py` genera capturas fijas y `scripts/gifs_readme.py` los GIF del README, en `docs/media/`.

El [informe de evaluación](USO_RESPONSABLE_IA.md) recoge el banco de 25 preguntas ejecutado con ambos proveedores reales.

## Sin probar

- Navegadores distintos de Chrome. Usa `color-mix()` y `:has()`, disponibles en las versiones actuales de Chrome,
  Edge, Firefox y Safari.
- Volúmenes mucho mayores que el de prueba.
