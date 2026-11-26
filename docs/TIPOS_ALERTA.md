# Tipos de alerta

La entrega (`anomalias.csv`) es por restaurante · canal · día y solo distingue caída y subida: es lo que puntúa F1.
Para negocio eso no basta. Un local que lleva seis semanas vendiendo un 20 % menos no da ningún día extremo, y una
comunidad entera a la baja salpica de alertas sueltas a todos sus locales. Por eso Vigía separa cuatro tipos
(`src/vigia/tipos.py`). `anomalias.csv` sale idéntico con y sin esta capa.

| Tipo | Qué es | Pregunta que responde | Cómo se detecta |
|---|---|---|---|
| **Día atípico** | Uno o pocos días muy fuera de lo habitual | ¿Qué pasó ese día? | Las alertas diarias de la entrega, agrupadas en días seguidos |
| **Cambio de nivel** | Escalón que se queda: desde un día concreto el local vende a otro nivel | ¿Qué cambió ese día y sigue así? | Desviación que se va acumulando, vía rápida (CUSUM) |
| **Cambio de tendencia** | Se aleja poco a poco, semana tras semana | ¿Hacia dónde va este local? | Desviación acumulada, vía lenta, y la desviación crece después de empezar |
| **Movimiento de zona** | Una comunidad entera por encima o por debajo varias semanas | ¿Es del local o de la zona? | Ventas de la comunidad frente a lo habitual, por semanas |

Cada alerta lleva desde cuándo (`fecha_inicio`), cuándo avisa Vigía (`fecha_aviso`), cuánto lleva (`dias`), si
sigue abierta, la desviación actual y los euros acumulados (`impacto_eur`). Salen en `outputs/tipos_alerta.csv`
con `vigia detectar` o con `vigia tipos`.

## Cómo se decide

**Lo habitual** es el patrón causal de `baseline.py`, el mismo de `vigia hoy`: cada día se compara solo con su
pasado, con el calendario de su provincia y descontando lo que se movió toda la red en ese canal. Por eso un cambio
de toda la red no sale como cambio de cada local ni como movimiento de zona.

**Estacionalidad propia.** A cada local se le descuenta cuánto se desviaba en esas mismas semanas del año anterior
(mediana de ±10 días, mismo día de la semana). Si un local de playa vende un 40 % más cada verano, el verano no es un
cambio. Sin este paso salían 315 cambios abiertos a la vez en la red; con él, 99 (umbrales del prototipo). El primer
año de cada serie no se evalúa: no hay con qué comparar.

**Cambios de nivel y de tendencia.** Dos acumuladores (CUSUM) por serie: uno rápido frente a las semanas recientes
(escalones) y otro lento frente a cómo estaba antes (derivas). Un día suelto no basta: cada día suma como mucho 3
unidades de variación y solo cuenta lo que pasa de una holgura. La alarma exige además 5 de los últimos 7 días del
mismo signo y un tamaño mínimo. Es nivel si el grueso de la desviación está desde el principio y tendencia si más
del 25 % se gana después de empezar.

**Vuelta a lo normal.** Tras un cambio temporal, lo habitual queda contaminado y la recuperación parece un cambio
del signo contrario. Un cambio contrario que empieza menos de 6 semanas después de cerrarse el anterior (12 semanas
en las zonas) no se avisa.

**Series que dejan de tener datos.** Si un local cierra o se da de baja un canal, el cambio se cierra en el último
día con datos. Solo sigue abierto si la serie tiene datos en la última semana.

**Movimiento de zona.** Por semanas, la desviación de cada local y canal de la comunidad frente a lo habitual en
los días comparables, y la de la comunidad es la mediana: tiene que moverse la mayoría de sus locales, no basta con
que uno caiga mucho (con la suma, un local que perdía un 35 % movía él solo una comunidad de 6). Hay movimiento si
esa mediana pasa del 5 % con el mismo signo 3 semanas seguidas, en comunidades con al menos 5 locales. Los euros son
la suma de todos. Los cambios de sus locales del mismo signo y a la vez se marcan `en_zona`: no
se avisan uno a uno por lo mismo.

Todos los umbrales están en `config/default.yaml`, sección `tipos`.

## En la app

Hoy enseña el estado de la red en el último día con datos: los cambios y zonas abiertos, en «Lo que se está moviendo
ahora», con su gráfico, desde cuándo, cuántos días y los euros acumulados, y una ficha con qué conviene revisar.
Los cambios de un local dentro de un movimiento de su comunidad no se cuentan aparte. Alertas los lista igual
encima de los días atípicos. La ficha de cada cambio dice además cuándo lo habría visto una revisión semanal con
los mismos avisos que Vigía («¿Y sin Vigía?», apartado siguiente): la fecha, cuántos días antes avisó Vigía y los
euros en juego en ese tiempo. Detalle en [`FRONT.md`](FRONT.md).

## Cómo se midió

Sin etiquetas, con un banco propio (`vigia tipos --banco`, semilla 7, salida en `outputs/rbe/banco_tipos.json`):

- 240 series reales elegidas al azar, en el segundo y tercer año. A la mitad se les mete un **escalón** (factor
  de 0,65 a 0,85 o de 1,15 a 1,40 desde un día y durante 8 semanas) y a la otra mitad una **rampa** (llega a ese
  factor en 6 semanas y se mantiene 2 más).
- Cuenta como detectado si sale un cambio nuevo del mismo signo, avisado mientras dura la inyección. Lo que el
  detector ya daba en esa serie sin inyectar no cuenta ni a favor ni en contra.
- 6 comunidades con una caída o subida de toda la comunidad (factor 0,82–0,92 o 1,08–1,18) durante 5 semanas.
- El ruido se mide como cambios por serie y año en los datos sin tocar: es lo que vería negocio.

### Resultados

| | Detectados | Retraso del aviso (mediana · p90) | Tipo bien clasificado |
|---|---:|---:|---:|
| Escalón | 59,2 % | 15 · 40 días | 80,3 % |
| Rampa | 37,5 % | 38 · 51 días | 46,7 % |
| Movimiento de zona | 5 de 6 | 20 días | — |

Por tamaño del cambio: 33,9 % de los menores del 20 %, 40,2 % entre el 20 y el 30 % y 69,6 % de los mayores del 30 %
(con escalones y rampas juntos).

En los datos sin tocar: 0,68 cambios por serie y año.

### Cómo se eligieron los umbrales

Con ese mismo banco, frente a los umbrales del prototipo sintético (vía rápida 9, lenta 12, holgura 0,6, frontera
nivel / tendencia 0,40, sin filtro de vuelta). La fila «Elegidos» sale del barrido de umbrales, que mide el ruido
en una de cada cuatro series; las demás, de `vigia tipos --banco` completo:

| | Escalón | Rampa | Rampa bien clasificada | Cambios por serie y año |
|---|---:|---:|---:|---:|
| Prototipo, sin descontar estacionalidad | — | — | — | — (5.330 cambios en la red, 315 abiertos) |
| Prototipo, descontando estacionalidad | 59,2 % | 40,0 % | 33,3 % | 1,43 |
| Elegidos: vía rápida 14, lenta 15, frontera 0,25 | 62 % | 43 % | 48 % | 0,78 |
| Elegidos + vuelta a lo normal (6 semanas) | 59,2 % | 37,5 % | 46,7 % | 0,68 |

Los mínimos de tamaño (`cambio_min_pct`) no movían nada: manda el umbral del acumulador. Con holgura 0,75 y vía
rápida 22 el ruido baja a 0,45, pero los escalones detectados caen al 52 %.

## En los datos del reto

`vigia detectar` del 26/11/2026, del 05/08/2023 al 30/09/2026. Los cambios se evalúan desde septiembre de 2024 (hace
falta un año previo). Sin contar los cambios dentro de un movimiento de zona:

| Tipo | Episodios | Avisos por semana | Abiertos el último día | Duración mediana |
|---|---:|---:|---:|---:|
| Día atípico | 5.223 | 31,7 | 10 | 1 día |
| Cambio de nivel | 1.109 (54 en zona) | 9,9 | 15 | 44 días |
| Cambio de tendencia | 431 (30 en zona) | 3,8 | 15 | 57 días |
| Movimiento de zona | 18 | 0,2 | 0 | 28 días |

## Cuánto antes avisa Vigía

`vigia tipos --ventaja` (después de `vigia detectar`; salida en `outputs/rbe/ventaja.json`, `ventaja.py`). Se compara
con una **revisión semanal** como la que haría un responsable sin Vigía: cada domingo mira la semana cerrada de cada
local y canal frente a lo habitual, y le salta el aviso cuando lleva varias semanas seguidas fuera de un umbral, en
el mismo sentido. Para no favorecer a Vigía, esa revisión usa el mismo «lo habitual» (con calendario, red y
estacionalidad propia ya descontados); sin Vigía compararía con el año pasado o con semanas previas.

Se mide en los cambios de nivel y de tendencia de los datos (sin etiquetas: es lo que se ganaría si son reales) y en
el banco, donde el inicio de cada cambio se conoce. «Días de ventaja» es el aviso de la revisión semanal menos el de
Vigía (positivo: Vigía antes), en los cambios que ven las dos.

| Revisión semanal | Avisos por serie y año | Vigía antes (datos: nivel · tendencia) | Ventaja mediana (datos) | Vigía antes (banco: escalón · rampa) | Ventaja mediana (banco) |
|---|---:|---:|---:|---:|---:|
| Típica: ±10 %, 2 semanas | 4,41 | 26,8 % · 31,9 % | −6 · −4 días | 25,5 % · 10,3 % | −5 · −8 días |
| Mismos avisos que Vigía: ±27,5 %, 2 semanas | 0,72 | 63,7 % · 70,5 % | +3 · +5 días | 66,7 % · 82,6 % | +3 · +7 días |
| Mismos avisos que Vigía: ±20 %, 3 semanas | 0,72 | 70,8 % · 80,5 % | +6 · +9 días | 79,4 % · 81,8 % | +9 · +9 días |

Vigía da 0,68 cambios por serie y año.

**Lectura.** Una revisión semanal laxa avisa antes que Vigía, unos 4 a 8 días, pero con 6,5 veces más avisos: en la
práctica nadie los mira todos. Con el mismo número de avisos, Vigía avisa antes en más del 60 % de los cambios, una
mediana de 3 a 9 días según lo exigente que sea la revisión. A igualdad de avisos, la revisión semanal también se
pierde más cambios de los datos: no ve 606 de los 1.055 cambios de nivel (±27,5 %, 2 semanas) frente a 67 con la
revisión laxa. En el banco, la de 2 semanas detecta el 64,2 % de los escalones (Vigía, 59,2 %) y el 30,8 % de las
rampas (Vigía, 37,5 %).

**Euros.** Los importes están escalados por restaurante: sirven para un local, no para sumar entre locales. Por eso
solo se da la mediana por cambio: con la revisión de 2 semanas y el mismo número de avisos, entre el aviso de Vigía y
el de la revisión semanal se acumulan 1.252 € (nivel) y 2.643 € (tendencia) frente a lo habitual, en euros escalados
del propio local.

## Limitaciones

- **El banco es pesimista.** Si la serie elegida ya tenía un cambio en ese momento, la inyección se suma a él y no
  cuenta como detectada. Y las inyecciones duran 8 semanas: una rampa que tarda 6 en llegar a su tamaño tiene poco
  margen.
- **Las rampas pequeñas se escapan.** Una deriva que gana un 15 % en seis semanas se parece mucho a la variación
  normal de un local. Se ve en la matriz semana a semana de La red antes de que Vigía avise.
- **Nivel y tendencia se confunden en las rampas**: más de la mitad se clasifican como nivel. Para negocio la
  acción es parecida (revisar qué cambió); el tipo es orientativo.
- **Sin año previo no hay cambios**: un local abierto hace menos de un año solo tiene días atípicos.
- **Zonas = comunidades.** No se miran provincias ni tipos de local (eso lo hacen los patrones de varios locales,
  `grupos.py`, con las alertas del día).
