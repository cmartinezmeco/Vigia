# El front

## Qué es

Una aplicación web sin dependencias ni paso de compilación: HTML, CSS y JavaScript propios, con los datos y la
tipografía dentro del mismo fichero. Se usa de dos maneras con la misma interfaz:

| | `vigia ejecutar` | `vigia servir` |
|---|---|---|
| Qué produce | `outputs/vigia_app.html` | http://localhost:8000 |
| Necesita | Nada. Doble clic, sin internet | Python (librería estándar) |
| Copilot | Respuestas estándar, calculadas en el navegador | IA generativa con control de cifras, si hay clave |
| Valoraciones | Se guardan en el navegador | Además, en `outputs/feedback.csv` |

Se eligió así por el contexto: una demo en una sala donde la red puede fallar, y un jurado al que se le puede
enviar un solo fichero.

## Vistas

- **Hoy.** Portada oscura con el titular escrito a partir de los datos, tres cifras, la red semana a semana y el
  mapa: cada restaurante es un punto coloreado por su desviación de las últimas 4 semanas, y los que tienen una
  alerta abierta laten. Debajo, «Qué mirar primero», el pulso de la red, dónde se concentran las caídas y mercado.
- **Alertas.** Filtros en una fila, lista por prioridad con miniatura de cada serie y detalle:
  explicación, qué revisar, cifras, gráfico de real frente a lo habitual con margen normal, periodo en alerta,
  festivos y campañas; recorrido del episodio (empezó, Vigía avisó, hoy); diferencia acumulada con proyección a
  4 semanas; venta media por día de la semana; palanca; por qué tiene esa prioridad; resto de canales; valoración.
  **Ajustar prioridad** abre tres controles con los pesos (euros, severidad, duración) y la lista se reordena al momento.
- **Red.** Matriz restaurantes × semanas (por país o marca; orden por caída, alertas o nombre) o mapa.
- **Ficha de restaurante.** Total, canal por canal, ubicación e historial.
- **Informe.** Resumen de la semana ya redactado: prioridades con su gráfico y qué revisar, mercado y tabla por
  marca y país. Se copia como texto o se imprime.
- **Método.** Cómo decide, cuánto acierta, efecto del calendario, umbrales y vocabulario.
- **Copilot** (panel lateral, con las alertas citadas como tarjetas), **buscador** (Ctrl K), **teclas** j/k o
  flechas para recorrer alertas, tema claro y oscuro.

## Decisiones de diseño

Antes de construir se revisaron las skills de diseño de frontend más usadas en GitHub, y de cada una se tomó lo
que aplica a una herramienta de trabajo (no a una landing):

| Fuente | Qué se tomó |
|---|---|
| `frontend-design` (Anthropic) | Decidir paleta, tipografía y layout a partir del tema; un solo gesto memorable y el resto en silencio; evitar los looks por defecto (crema con serif, negro con verde ácido, tarjetas idénticas) |
| `impeccable` (pbakaus) | Modo «operar»: la estructura es la de una herramienta conocida; el carácter entra por tipo, paleta, densidad y un gesto propio. Una familia tipográfica, escala fija, estados completos, movimiento solo para indicar cambios. Sin rótulos sobre los títulos, sin texto en degradado, sin borde lateral de color en tarjetas |
| `ui-ux-pro-max` (nextlevelbuilder) | Reglas de gráficos: anomalías como línea con zona resaltada y anotación; mapa de calor con escala divergente y leyenda numérica; nunca distinguir solo por color |
| `taste-skill` (Leonxlnx) | Poco aplicable: está orientada a landings. Se comparte el criterio de evitar plantillas |

Cómo se traduce:

- **Gesto propio: la red de un vistazo.** La portada es el vigía mirando la red de noche: un mapa oscuro con cada
  local como un punto y un haz de luz arriba a la derecha. El pulso de la red hace lo mismo en el tiempo: cada
  restaurante es una fila de semanas coloreadas por cuánto se aparta de su propio nivel.
- **Movimiento con función.** El trazo de la serie se dibuja al abrir una alerta, los locales con alerta abierta
  laten en el mapa y el copilot escribe la respuesta. Todo se desactiva con «reducir movimiento».
- **Paleta.** Carril lateral azul petróleo, mesa de trabajo clara y fría, un acento verde azulado para selección y
  acciones. Rojo y azul solo para «por debajo» y «por encima». El ámbar se reserva a «abierta».
- **Tipografía.** Una sola familia, Schibsted Grotesk (licencia OFL), incrustada en el fichero.
- **Prioridad con forma, no solo con color.** Tres barras como la cobertura de un móvil, más el número.
- **Hechos en filas con líneas finas** en lugar de tarjetas iguales.
- **Texto de interfaz en lenguaje de negocio.** Los botones dicen lo que hacen; los estados vacíos dicen qué hacer.
- **Accesibilidad.** Foco visible, navegación por teclado, tabla alternativa a cada gráfico, leyenda siempre
  presente, tema oscuro con sus propios colores y respeto a «reducir movimiento».

## Cómo está construido

```
src/vigia/web.py            datos_app() arma el JSON; construir_html() lo ensambla; crear_servidor() expone la API
src/vigia/web/app.html      estructura
src/vigia/web/app.css       sistema visual (variables de color para claro y oscuro)
src/vigia/web/app.js        vistas, gráficos SVG propios, copilot local, buscador
src/vigia/web/schibsted-grotesk.woff2   tipografía
src/vigia/web/mapa.json     contornos de países (Natural Earth, dominio público, vía world-atlas)
src/vigia/geo.py            coordenadas aproximadas de provincias; si el maestro trae `lat` y `lon`, se usan esas
```

API del servidor: `GET /api/estado`, `POST /api/copilot`, `POST /api/explicar`, `POST /api/feedback`.

El mapa sitúa cada restaurante en la capital de su provincia, repartiendo los de una misma provincia alrededor:
es una posición aproximada, suficiente para ver zonas pero no direcciones.

El fichero pesa unos 3,6 MB con 48 restaurantes y 2 años diarios. Con más datos se recorta automáticamente el
histórico embebido (`PUNTOS_MAX` en `web.py`).

## Revisión con skills de diseño

La versión actual pasó tres revisiones, en este orden.

### 1. Emil Kowalski (`emil-design-eng`) e Impeccable

Revisión de movimiento según el marco de decisión de Emil Kowalski (¿debe animarse?, ¿con qué propósito?, ¿qué
curva?, ¿cuánto dura?):

| Antes | Después | Por qué |
| --- | --- | --- |
| La vista entera volvía a animarse en cada filtro | Solo entra animada al cambiar de sección | Lo que se hace decenas de veces al día no se anima |
| El trazo del gráfico se dibujaba en cada alerta, también con j/k | Solo la primera vez al llegar a la vista; nunca con teclado | Las acciones de teclado no se animan |
| Trazo de 900 ms; entrada de 320 ms | 600 ms (explicativo, una vez) y 220 ms | La interfaz responde por debajo de 300 ms |
| Curvas por defecto de CSS | `cubic-bezier(.23,1,.32,1)` para entradas, curva de cajón para el copilot | Las curvas por defecto son blandas; ease-out fuerte responde al instante |
| Botones sin respuesta al pulsar | `scale(.97)` al pulsar, 160 ms | Lo que se pulsa debe notarse pulsado |
| `transition: background .15s` | Propiedades y curva explícitas | Evitar transiciones implícitas |
| El copilot aparecía de golpe | Entra desde su borde con `@starting-style`; al cerrar desaparece sin esperar | Evitar cambios bruscos; la salida, más rápida que la entrada |
| La respuesta del copilot tardaba ~1,5 s en escribirse | Menos de medio segundo | La velocidad percibida importa tanto como la real |
| Efectos al pasar el ratón sin distinguir táctil | Dentro de `@media (hover: hover) and (pointer: fine)` | En táctil el hover se dispara al tocar |
| Movimiento reducido = todo apagado | Se mantiene un fundido corto, se quita el desplazamiento | Reducir no es eliminar |
| «Qué mirar primero» aparecía de una vez | Escalonado de 40 a 15 ms entre filas, solo al llegar | Entradas en grupo, cortas y no uniformes |

Detector de Impeccable (`npx impeccable detect`, reglas deterministas sobre la página renderizada):

| Vista | Antes | Después |
| --- | --- | --- |
| Hoy | 5 | 1 |
| Alertas | 6 | 0 |
| Red | sin medir | 0 |
| Informe | 5 | 0 |
| Método | 10 | 0 |

Corregido: contraste por debajo de 4,5:1 en texto secundario y en el ámbar de «abierta»; gris sobre el carril de
color; resplandor radial decorativo en la portada (eliminado); líneas de más de 80 caracteres; palabras sueltas al
final de párrafo (`text-wrap: pretty`); saltos de nivel en los encabezados y jerarquía tipográfica plana.

Queda un aviso, que se mantiene a propósito: el detector ve el mapa de la portada como «ilustración hecha con formas».
Es un gráfico de datos (contornos reales de países y un punto por restaurante), no una ilustración decorativa.

### 2. Taste Skill

Está escrita para webs de marketing, no para herramientas, así que solo se aplicó lo que se traslada:
los botones responden al pasar y al pulsar, las tarjetas enlazadas suben 2 px, la portada entra una sola vez,
ninguna tarjeta ni sección aparece con fundido al hacer scroll, no hay violeta, y cada pantalla enseña el producto
real con datos reales. No se usó su kit de plantillas ni su generador de páginas.

### 3. Playwright y Figma

- **Playwright.** `tests/test_e2e.py` recorre todas las vistas en cinco combinaciones de tamaño y tema y un recorrido
  completo de uso (mapa, alertas, filtros, prioridad ajustable, valoración, copilot, buscador, teclado, informe, tema).
  Comprueba errores de consola, desbordes horizontales y que el movimiento solo aparece donde debe. En la primera
  pasada encontró un desborde de 17 px en el informe en móvil, ya corregido. `scripts/capturas.py` genera las
  capturas de `docs/capturas/`.
- **Figma.** El front está reconstruido en Figma con capas editables, sin capturas pegadas:
  [Vigía · radar de ventas (IndesIAhack RBE)](https://www.figma.com/design/2VqCF0VsxFiGIjsjX9FTxh).
  - *Componentes y fundamentos*: 34 variables de color (las de `app.css`), 12 estilos de texto en
    Schibsted Grotesk, 8 iconos y los componentes Navegación/elemento, Prioridad/glifo, Chip,
    Botón, Alerta/fila, Cifra y Hecho, con propiedades de texto, booleanas y de intercambio.
  - *Pantallas*: Hoy, Alertas con el detalle de A00001 y Red (pulso de un año), a 1440 px.
    Los gráficos son vectores con los datos reales de la demo: mapa, barras semanales,
    minigráficos, serie diaria con banda y los mapas de calor celda a celda (48 × 52).
  - El plan gratuito de Figma solo permite un modo por colección, así que el tema oscuro sigue
    definido en `app.css` y no como segundo modo de las variables.

## Sin probar

- El copilot con una API real de IA. La ruta está probada con un modelo simulado.
- Navegadores distintos de Chrome. Usa `color-mix()` y consultas de contenedor, disponibles en las versiones
  actuales de Chrome, Edge, Firefox y Safari.
- Volúmenes mucho mayores que el de prueba.
