# El front

## Qué es

Una aplicación web sin dependencias ni paso de compilación: HTML, CSS y JavaScript propios, con los datos y la
tipografía dentro del mismo fichero. Se usa de dos maneras con la misma interfaz:

| | `vigia ejecutar` | `vigia servir` |
|---|---|---|
| Qué produce | `outputs/vigia_app.html` | http://localhost:8000 |
| Necesita | Nada. Doble clic, sin internet | Python (librería estándar) |
| Asistente | Respuestas preparadas en el navegador con los datos de Vigía | Con IA configurada, las redacta la IA (`/api/copilot`) y el motor comprueba las cifras |
| Explicación de cada alerta | La del motor, en lenguaje de negocio | Con IA, la redacta la IA (`/api/explicar`) con el mismo control de cifras |
| Valoraciones | Se quedan en la sesión del navegador | Además se guardan en `outputs/feedback.csv` (`/api/feedback`) |

Se eligió así por el contexto: una demo en una sala donde la red puede fallar, y un jurado al que se le puede
enviar un solo fichero. Si el servidor o la IA fallan, la app sigue funcionando con las respuestas del navegador.

## El estilo: Cristal

Ventanas de cristal sobre un paisaje al atardecer (cielo lavanda, sol, montes) que se mueve un poco con el ratón.

- **Color.** Acento violeta `#5B3BFF` (en oscuro `#6E52FF`). Rojo y azul solo para «cae» y «sube». El degradado
  queda para el logo y los anillos de prioridad.
- **Tipografía.** Funnel Display en títulos y Funnel Sans en texto (licencia OFL), incrustadas en el fichero.
- **Formas.** Círculos donde ayudan a leer: cifras en arcos, el dial del simulador, los anillos de tareas y de
  prioridad.
- **El mapa manda.** En la portada es la ventana más grande.
- **Navegación.** Un riel vertical de secciones a la izquierda que se despliega al pasar el ratón; en móvil pasa a
  ser una barra de pestañas abajo. Los filtros se abren desde «Filtros» en Alertas y la búsqueda en lenguaje
  natural, desde el asistente.
- **Claro y oscuro**, con colores propios para cada modo.
- **Logo: el catalejo.** Un catalejo en 3D (tramos vistos en perspectiva, `LOGO` en `app.js`; prototipo en
  `prototipos/logo/catalejo-clasico.html`). Fijo en el riel y en el favicon. Al abrir la app, la primera vez en cada
  sesión, corre una vez: gira hacia nosotros, nos acercamos al ocular y su aro se convierte en el visor con la línea
  de ventas y el pico. Se salta con un clic o Esc y no aparece con «reducir movimiento».

## Vistas

- **Hoy.** Saludo con lo que hay que mirar, el mapa de la red (las regiones con alertas abiertas laten; al pulsar
  una se acerca a sus locales), las cifras del día en arcos, el briefing en baraja (una carta por alerta abierta,
  con su gráfico y el plan de la IA para aceptarlo), la red semana a semana, el simulador «¿y si no hacemos
  nada?», la bandeja de tareas y el pulso por país.
- **Alertas.** Todas las alertas en tarjetas con su anillo de prioridad, abiertas primero. Filtros por estado,
  marca, país, canal, dirección y tipo, o escribiendo al asistente como se habla («BK de Madrid que caen»).
- **La red.** Mapa con rebobinar (reproduce día a día qué alertas habría tenido abiertas Vigía), cada marca frente
  a lo habitual y la matriz semana a semana por niveles: país → región → local.
- **Tareas.** Los pasos de los planes aceptados, de «Pendiente» a «En curso» y «Hecho».
- **Ajustes y ayuda.** Tema, sonido, pesos de la prioridad y una guía rápida.
- **Detalle de una alerta.** Ventana grande con un índice lateral numerado y cada apartado en su tarjeta: resumen,
  ventas frente a lo habitual, qué hacer, por qué no es ruido, prioridad (con los pesos ajustables), impacto, pregunta
  a la IA y fuentes de cada cifra. Al final, la valoración. En móvil ocupa la pantalla entera y el índice se oculta.

## Reglas de diseño

Aprendidas a base de iterar; conviene no romperlas:

- **Nada borroso.** Ni `filter: blur`, ni giros 3D, ni `translate(-50%)` (medios píxeles) sobre texto en reposo, ni
  escalar texto con `transform`.
- **Fluidez.** Sin `backdrop-filter` en superficies grandes ni en muchas a la vez (el cristal se imita con capas
  translúcidas); nada de variables CSS en `:root` que cambien con el ratón; animar solo `transform` y `opacity`.
- **Repintar no anima.** Al filtrar o repintar una vista no se repite su animación de entrada.
- **Menús rectangulares** y con `overflow: hidden`, para que nada se salga.
- **Nombres de clase propios.** Los gráficos usan `.activo` en `.graf`; no se reutilizan nombres genéricos para otras cosas.
- **Cifras y unidades juntas.** «14,9 %» o «−32 k€» nunca se parten entre dos líneas.
- **«Reducir movimiento»** apaga el paralaje, las barajas y las entradas.

## Cómo está construido

```
src/vigia/web.py                 datos_app() arma el JSON completo; datos_front() lo compacta para la interfaz;
                                 construir_html() lo ensambla en un fichero; crear_servidor() expone la API
src/vigia/web/app.html           estructura: paisaje, riel, escena, filtros, detalle
src/vigia/web/app.css            estilo Cristal (variables de color para claro y oscuro; móvil por debajo de 760 px)
src/vigia/web/app.js             tres partes: núcleo (datos, gráficos SVG, mapa, matriz, detalle, asistente),
                                 kit (filtros, plan, tareas, rebobinar, ajustes, rutas, servidor) y la composición Cristal
src/vigia/web/funnel-*.woff2     tipografía Funnel (OFL)
src/vigia/web/mapa.json          contornos de países (Natural Earth, dominio público, vía world-atlas)
src/vigia/geo.py                 coordenadas aproximadas de provincias; si el maestro trae lat y lon, se usan esas
```

API del servidor: `GET /api/estado`, `POST /api/copilot`, `POST /api/explicar`, `POST /api/feedback`. Al abrirse
por http, la app consulta `/api/estado`; si hay IA, el asistente, las preguntas del detalle y la explicación pasan
por el servidor. Las valoraciones de la app («Sí, era real», «Tenía explicación», «Falsa alarma») se guardan como
`util`, `conocida` y `ruido`.

El mapa agrupa los locales por región y sitúa cada uno en la capital de su provincia: posición aproximada,
suficiente para ver zonas pero no direcciones. La interfaz lleva las 40 alertas más prioritarias con medio año de
serie; el fichero pesa unos 0,5 MB con 48 restaurantes. Con más datos se recorta el histórico embebido
(`PUNTOS_MAX` en `web.py`).

## Pruebas

`tests/test_e2e.py` (Playwright) recorre Hoy, Alertas, La red, Tareas, Ajustes y el detalle de una alerta a 1440,
1024 y 390 px, en claro y oscuro, y comprueba que no hay errores de consola ni nada que se salga de la pantalla.
Además hace un recorrido de uso (mapa, briefing, filtros, búsqueda desde el asistente, detalle, plan, tareas,
rebobinar, tema y asistente) y prueba `vigia servir` con una IA simulada: el asistente y la explicación llegan del
servidor y la valoración acaba en `feedback.csv`.

`scripts/capturas.py` genera capturas fijas y `scripts/gifs_readme.py` los GIF del README, en `docs/media/`.

## Sin probar

- El asistente con una API real de IA. La ruta está probada con un modelo simulado.
- Navegadores distintos de Chrome. Usa `color-mix()` y `:has()`, disponibles en las versiones actuales de Chrome,
  Edge, Firefox y Safari.
- Volúmenes mucho mayores que el de prueba.
