# Guía para conectar los datos de RBE

Los datos del reto son las ventas diarias de 541 restaurantes Burger King de España por canal (sala, domicilio y
autoking), del 01/07/2023 al 30/09/2026, con el maestro de restaurantes y un calendario por provincia y día.
**Nunca se suben al repositorio**: `data/rbe/` está en `.gitignore`.

## 1. Colocar los ficheros

Del paquete del reto se copian a `data/rbe/` **solo** los ficheros para estudiantes:

```
data/rbe/
  ventas_diarias.csv    restaurante · fecha · canal · ventas · tickets · ticket_medio
  restaurantes.csv      maestro: provincia, tipología, tamaño… y primera_venta / ultima_venta
  calendario.csv        una fila por provincia y día: festivos, vísperas, puentes, Navidad, Semana Santa…
```

## 2. Cargar con `config/rbe.yaml`

```bash
vigia -c config/rbe.yaml ejecutar
```

`config/rbe.yaml` solo lleva lo que cambia respecto a `config/default.yaml`:

| Ajuste | Qué hace |
|---|---|
| `ficheros.ventas: ventas_diarias` | Nombre del fichero de ventas, configurable (por defecto `ventas`) |
| `cache_parquet: true` | Guarda una copia en parquet en `data/rbe/.cache/`; las siguientes cargas leen la copia mientras el CSV no cambie |
| `columnas.restaurantes` | `primera_venta` y `ultima_venta` son la apertura y el cierre; `comunidad_autonoma` es la zona |
| `restaurantes_defecto` | Marca y país para los 11 restaurantes sin datos de maestro |
| `calendario_por: provincia` | El calendario se cruza por **fecha + provincia**, no por país |
| `calendario_columnas` | Columnas del calendario que se conservan para cada serie: `tipo_festivo, vispera_festivo, post_festivo, puente, navidad, semana_santa, fecha_especial, tipo_dia, periodo_especial` |
| `calendario_flags` | `festivo` = `tipo_festivo` o `fecha_especial` con valor; `no_lectivo` = `vispera_festivo = 1` |
| `canales_entrega` | Canales que admite `anomalias.csv`: la serie TOTAL del restaurante es interna |

### Decisiones de la carga

- **Un día sin fila no es un cero.** Es un día sin ventas (cierre, canal sin servicio o dato que falta) y no se
  evalúa. Antes se rellenaba con 0 y cada hueco acababa siendo una falsa caída.
- **El calendario se lee con `keep_default_na=False`**: un vacío significa «no», no «dato que falta».
- **`tipo_dia` no sirve para descontar días:** su «vispera» incluye los viernes y su «festivo», los sábados. Se
  conserva, pero los indicadores salen de `tipo_festivo`, `vispera_festivo` y `fecha_especial`.
- **Los 11 restaurantes sin datos de maestro** se cargan igual. Como no tienen provincia, usan un calendario
  nacional de respaldo: para cada día, el valor que tiene la mayoría de provincias. Quedan marcados en
  `panel.series.calendario_respaldo`.
- **Alta y baja de cada canal:** el primer y el último día con ventas de cada serie, en `alta_canal` y
  `baja_canal`. La apertura y el cierre del restaurante salen de `primera_venta` y `ultima_venta`.
- **La serie TOTAL** (suma de los canales del restaurante) se sigue calculando para uso interno, con
  `entrega = False`: lo que se entregue debe filtrar por `panel.series.entrega`.

### Comprobaciones (`tests/test_datos_rbe.py`)

Con los datos en `data/rbe/`, las pruebas comprueban que:

- Los recuentos coinciden con el enunciado: 1.377.194 filas, 541 restaurantes, 1.188 días, 48 provincias,
  57.024 filas de calendario y las filas y restaurantes de cada canal.
- El panel tiene exactamente 1.377.194 datos en las 1.325 series entregables y ningún cero inventado.
- Los 11 restaurantes sin maestro tienen serie y calendario de respaldo.
- La carga tarda menos de 30 s con la caché en parquet.

Sin los datos, estas pruebas se saltan y el resto usa ficheros pequeños inventados con el mismo formato.

### Si llegan a nivel de ticket

Con `nivel_ticket: true`, `ventas.csv` debe tener `restaurante_id`, `canal`, `fecha_hora` e `importe`, una fila por
ticket. `io.agregar_tickets` los suma a restaurante · día · canal. Con `tramos=True` añade el tramo horario
(desayuno, comida, merienda, cena); la detección por tramo no está implementada.

Si las columnas de ticket tienen otros nombres, renómbralas antes o ajusta los argumentos `col_fecha_hora` y
`col_importe` de `agregar_tickets`.

### Si falta algo

| Falta | Qué pasa |
|---|---|
| `restaurantes.csv` | Se crea un maestro mínimo. Sin país, todos los locales forman un único grupo de comparables por canal |
| `calendario.csv` | No se descuentan festivos ni campañas: habrá alertas en festivos. Conviene al menos un calendario de festivos |
| Columna `marca` en calendario | El calendario se aplica por país |
| `etiquetas.csv` | No se calcula F1; se valida revisando el top de alertas |
| Fechas de apertura y cierre | Los primeros 70 días de cada serie quedan igualmente sin puntuar |

## 3. Comprobar tras la primera ejecución

- [ ] El número de restaurantes, series y días del primer mensaje coincide con lo esperado.
- [ ] `outputs/rbe/efectos_calendario.csv` tiene sentido (un festivo sube o baja lo que negocio esperaría).
- [ ] No hay cientos de alertas el mismo día: si las hay, falta un festivo o evento en el calendario.
- [ ] Las 20 primeras alertas, revisadas con el mentor, tienen sentido.

El perfil `config/rbe.yaml` y cualquier configuración que lea de `data/rbe/` escriben las alertas,
el HTML y las valoraciones en `outputs/rbe/`. Git ignora ambas carpetas y `anomalias.csv`. Para
datos reales en otra ubicación, usa el perfil `rbe.yaml` o indica `salida.dir: outputs/rbe` en tu YAML.
Las salidas de ejemplo versionadas en `outputs/` proceden del conjunto sintético.

### Comprobación antes del commit

Ejecuta `python scripts/comprobar_datos.py` después de preparar los archivos con `git add`. Revisa el
contenido preparado y avisa si encuentra rutas protegidas, filas con identificador, fecha e importe,
posibles claves o archivos de más de 5 MB fuera de los recursos visuales permitidos. El aviso solo
muestra la ruta y el motivo. Una fila sintética con el mismo formato también puede activar el aviso.

Para automatizarlo, añade estas líneas a `.git/hooks/pre-commit` (o al directorio configurado en
`core.hooksPath`). Si ya tienes un hook, añade el comando a ese hook. En sistemas Unix, dale permiso
de ejecución con `chmod +x .git/hooks/pre-commit`.

```sh
#!/bin/sh
python scripts/comprobar_datos.py || exit $?
```

## 4. Etiquetas y calibración

`etiquetas.csv` necesita: `evento_id, restaurante_id, canal, tipo, fecha_inicio, fecha_fin` (y `pais` para eventos
de mercado, con `restaurante_id = *`). `tipo` debe ser `puntual`, `cambio_nivel`, `cambio_tendencia` o `mercado`;
`canal` puede ser `TODOS`.

Si las etiquetas de RBE tienen otra forma (por ejemplo una marca por restaurante y día), hay que convertirlas:
días contiguos del mismo restaurante forman un evento `puntual`; periodos largos, un `cambio_nivel`.

```bash
vigia -c config/rbe.yaml calibrar            # escribe config/calibrado.yaml
```

La calibración elige umbrales en el primer 60 % del periodo y los valida en el resto. Para usarlos, copia el bloque
`deteccion` de `config/calibrado.yaml` a `config/rbe.yaml`.

## 5. Umbrales que más mueven el resultado

| Parámetro | Por defecto | Subirlo | Bajarlo |
|---|---|---|---|
| `deteccion.z_puntual` | 4,0 | Menos alertas puntuales, más seguras | Más cobertura, más ruido |
| `deteccion.desviacion_min_pct` | 0,12 | Ignora desviaciones pequeñas | Avisa de desviaciones menores |
| `deteccion.cusum_h_rapido` / `cusum_h_lento` | 9 / 12 | Cambios más seguros, aviso más tardío | Aviso antes, más falsos cambios |
| `deteccion.cambio_min_pct` | 0,07 | Solo cambios grandes | Cambios más sutiles |
| `baseline.ajuste_comparables` | true | | `false`: un movimiento de todo el país sale también en cada restaurante |
| `priorizacion.impacto_ref_eur` | 2.500 | Hace falta más impacto para subir | Las alertas pequeñas suben |
| `priorizacion.factor_subidas` | 0,7 | Las subidas pesan como las caídas (1,0) | Las subidas pesan menos |

## 6. Preguntas para el mentor el primer día

1. ¿Hay etiquetas históricas? ¿Marcan un día, un periodo o un restaurante entero?
2. ¿Cómo calcula el jurado el F1: por evento o por restaurante y día?
3. ¿Qué retraso se admite al avisar de un cambio de tendencia?
4. ¿Cuánto histórico hay por restaurante?
5. ¿Qué canales existen? ¿Hay tramo horario?
6. ¿El calendario incluye campañas por marca y país?
7. ¿Un movimiento general del país debe contarse como anomalía de cada restaurante?
8. ¿Qué proveedor de IA generativa se puede usar y con qué clave?
