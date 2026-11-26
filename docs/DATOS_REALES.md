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
  validar_entrega.py    validador oficial del reto
```

## 2. Cargar con `config/rbe.yaml`

```bash
python scripts/reproducir.py --solo-comprobar
vigia -c config/rbe.yaml detectar
python data/rbe/validar_entrega.py outputs/anomalias.csv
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

### Si falta algún fichero

`python scripts/reproducir.py --solo-comprobar` enumera los ficheros ausentes. `make todo` y el script completo aplican la comprobación antes de la detección. Consulta el [flujo desde cero](../README.md#reproducir-desde-cero).

## 3. Comprobar tras la primera ejecución

- [ ] Los recuentos de carga coinciden con los del enunciado.
- [ ] El validador oficial acepta `outputs/anomalias.csv`.
- [ ] `outputs/avisos_red.csv` y las alertas diarias separan los eventos generales de los casos locales.
- [ ] La aplicación abre `outputs/vigia_app.html` o responde con `vigia servir`. El histórico servido lee los Parquet de `outputs/rbe/`.

Git ignora `data/rbe/` y `outputs/`. El banco del chat usa los ejemplos de `tests/fixtures/`.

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

## 4. Calibración

Con `vigia calibrar`, sin etiquetas y con validación temporal: `docs/CALIBRACION.md`.

## 5. Dónde consultar los umbrales

Los umbrales de la regla diaria están en el bloque `reto` de `config/rbe.yaml`. Los cambios de nivel, tendencia y zona tienen su propio bloque `tipos` en `config/default.yaml`. Consulta el [informe técnico](INFORME_TECNICO.md#3-cómo-se-fijaron-los-parámetros) y [Tipos de alerta](TIPOS_ALERTA.md) para ver cómo se eligieron y midieron.
