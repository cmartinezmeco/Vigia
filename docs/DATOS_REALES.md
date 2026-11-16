# Guía para conectar los datos de RBE

El enunciado anuncia datos de ventas a nivel de ticket y canal para un conjunto acotado de restaurantes, más
calendario y maestro de restaurantes. Varias cosas están marcadas como pendientes de validar (granularidad, histórico,
anonimización, variables y etiquetas), así que esta guía cubre las dos formas en que pueden llegar.

## 1. Colocar los ficheros

```
data/rbe/
  ventas.csv          (o .parquet)
  calendario.csv
  restaurantes.csv
  etiquetas.csv       (opcional)
```

## 2. Escribir `config/rbe.yaml`

Solo lo que cambia respecto a `config/default.yaml`. A la izquierda el nombre canónico; a la derecha, el de RBE.

```yaml
datos:
  dir: data/rbe
  nivel_ticket: false
  columnas:
    ventas:
      restaurante_id: store_id
      fecha: business_date
      canal: channel
      ventas: net_sales
      tickets: transactions
    restaurantes:
      restaurante_id: store_id
      nombre: store_name
      marca: brand
      pais: country
      fecha_apertura: open_date
      fecha_cierre: close_date
    calendario:
      fecha: date
      pais: country
      festivo: is_holiday
      campania: is_campaign
```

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

## 3. Ejecutar y comprobar

```bash
vigia -c config/rbe.yaml ejecutar
```

Lista de comprobación tras la primera ejecución:

- [ ] El número de restaurantes, series y días del primer mensaje coincide con lo esperado.
- [ ] `outputs/efectos_calendario.csv` tiene sentido (un festivo sube o baja lo que negocio esperaría).
- [ ] No hay cientos de alertas el mismo día: si las hay, falta un festivo o evento en el calendario.
- [ ] Las alertas de «venta cero» corresponden a cierres reales y no a huecos de carga.
- [ ] Las 20 primeras alertas, revisadas con el mentor, tienen sentido.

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
