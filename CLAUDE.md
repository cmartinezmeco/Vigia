# Vigía · contexto para Claude

Prototipo para el reto **Restaurant Brands Europe** de **IndesIAhack 2026**. Detecta, prioriza y explica
anomalías y cambios de tendencia en las ventas de unos 1.300 restaurantes (Burger King, Popeyes y Tim Hortons
en España, Portugal e Italia). Se evalúa con F1 y con la presentación a negocio.

Todo el texto (código, interfaz, documentación, commits y PR) va en **español** y en lenguaje de negocio.

## Cómo se trabaja en este repo

- **Nunca** se hace commit ni push a `main`. Cada cambio va en su propia rama (`feat/…`, `fix/…`, `docs/…`,
  `chore/…`) y entra por PR contra `main`.
- Al abrir el PR se rellena la plantilla `.github/pull_request_template.md`: «Qué cambia», «Tipo de cambio»,
  «Cómo se ha probado», «Capturas» y «Antes de pedir revisión». Con `gh pr create`, pásala con
  `--body-file` (o cópiala en `--body`) y marca las casillas que apliquen; no la dejes vacía.
- Los commits van con la identidad git del usuario, sin líneas `Co-Authored-By` ni pies de «Generated with».
- Commits pequeños y con mensaje en español: `tipo(ámbito): qué cambia`.
- En Windows/OneDrive los ficheros pueden salir modificados solo por los finales de línea. Antes de hacer
  commit, comprueba `git diff --ignore-cr-at-eol --stat` y añade solo los ficheros con cambios reales,
  uno a uno (nunca `git add .` ni `git add -A`).
- No se suben claves de API, datos reales de RBE (`data/rbe/`) ni `outputs/` regenerados sin querer.

## Comandos

```
pip install -e ".[app,dev]"
vigia generar      # datos sintéticos -> data/sintetico/
vigia ejecutar     # pipeline completo -> outputs/ (incluye outputs/vigia_app.html, la app en un fichero)
vigia servir       # app web en http://localhost:8000 (copilot con IA si hay clave configurada)
pytest -q
```

## Arquitectura

- Motor: `src/vigia/` → `baseline.py` (lo habitual), `detect.py`, `prioritize.py` (puntuación 0-100),
  `explain.py`, `genai.py` (IA con control de cifras), `evaluate.py`, `pipeline.py`, `cli.py`.
- Front: `src/vigia/web.py` + `src/vigia/web/`. Sin dependencias ni compilación.
  - `datos_app(res)` arma el JSON completo y `datos_front(res)` lo compacta para la interfaz.
  - `construir_html()` incrusta `app.css` (con `/*__FUENTE__*/`), `app.js` y los datos (`/*__DATOS__*/`) en
    `app.html`. Las fuentes `funnel-display.woff2` y `funnel-sans.woff2` (OFL) van incrustadas en base64:
    la app funciona sin internet.
  - `app.js` tiene tres partes concatenadas: **core** (datos, gráficos SVG, mapa, matriz, panel de detalle,
    bot), **kit** (filtros, plan, tareas, rebobinar, ajustes, rutas) y la **composición Cristal**.
  - API del servidor: `GET /api/estado`, `POST /api/copilot`, `POST /api/explicar`, `POST /api/feedback`.
- Prototipos de diseño, en `prototipos/` (v2 a v8; el estilo elegido es `prototipos/v8`). Se iteran en HTML
  y lo que se elige se lleva a `src/vigia/web/`.

## Estilo de la app: «Cristal»

Es el estilo elegido tras muchas iteraciones. Hay que respetarlo:

- **Tono visionOS:** ventanas de cristal sobre un paisaje al atardecer (cielo lavanda, sol, montes) con
  paralaje suave. Riel vertical de secciones a la izquierda, que se despliega en un panel rectangular.
  Barra de búsqueda y filtros flotante abajo. Asa bajo las ventanas principales.
- **Color:** acento violeta `#5B3BFF` (en oscuro `#6E52FF`). Rojo y azul solo para «cae» y «sube». El
  degradado solo en el logo y en los anillos de prioridad.
- **Tipografía:** Funnel Display en títulos y Funnel Sans en texto. Nada de Inter, Plus Jakarta, Bricolage,
  Space Grotesk ni otras «de IA por defecto».
- **Formas:** círculos donde ayudan a leer (cifras en arcos, dial del simulador, anillos de tareas y de
  prioridad).
- **El mapa siempre es lo principal:** en la portada es la ventana más grande.
- **Lenguaje:** el de siempre, normal y de negocio; nada temático ni inventado.
- **Vistas:** Hoy (mapa, cifras, briefing en baraja, semana a semana, simulador, tareas, pulso por país),
  Alertas, La red (mapa con rebobinar, por marca, matriz por niveles), Tareas y Ajustes. Modo claro y
  oscuro.
- **Detalle de alerta:** ventana grande con índice lateral numerado y cada apartado en su propia tarjeta.

## Reglas aprendidas (no repetir errores)

- **Nada borroso:** ni `filter: blur`, ni giros 3D, ni `translate(-50%)` (medios píxeles) sobre texto en
  reposo.
- **Fluidez:**
  - Sin `backdrop-filter` en superficies grandes ni en muchas a la vez; el cristal se imita con capas
    translúcidas.
  - Nada de variables CSS en `:root` que cambien con el ratón (recalculan toda la página).
  - Animar solo `transform` y `opacity`; no animar `z-index`.
  - Medir los fotogramas por segundo antes y después.
- **Nombres de clase:** los gráficos usan `.activo` en `.graf`; no reutilices nombres genéricos
  (`.activo`, `.on`…) para otras cosas. Ya rompió el tooltip una vez.
- **Repintar no anima:** al repintar una vista no se repite su animación de entrada.
- **Menús:** los que se despliegan, rectangulares y con `overflow: hidden`, para que nada se salga.
- **Estilo frente a estructura:** si piden estilo, se toca el estilo; la estructura cambia solo si se pide.
- **Antes de dar algo por terminado:** probar todas las vistas en claro y oscuro con Playwright, sin
  errores de consola ni desbordes horizontales.

## Pendiente conocido

- `tests/test_e2e.py` recorre el front anterior: hay que reescribirlo para el actual (vistas, detalle,
  filtros, tema, 1440, 1024 y 390 px).
- Adaptar el front a móvil (390 px).
- El bot responde en el navegador: con `vigia servir` y la IA configurada debería usar `/api/copilot`,
  guardar las valoraciones del detalle en `/api/feedback` y pedir la explicación a `/api/explicar`.
- `docs/FRONT.md` y `docs/capturas/` describen el front anterior.
