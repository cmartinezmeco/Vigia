# Paso a producción y costes

Qué hace la IA, qué se automatiza, qué decide una persona, cómo se gobierna el dato y cuánto cuesta llevar Vigía a
un piloto de 20 locales, a Burger King España (541 restaurantes) y a toda la red de RBE (1.300). La arquitectura
está en [`ARQUITECTURA.md`](ARQUITECTURA.md).

> **Cómo leer las cifras.** Las referencias [n] se consultaron el 25/11/2026. Los importes del piloto son estimaciones. El [banco de 25 preguntas](USO_RESPONSABLE_IA.md#comparación-con-azure-openai) ya mide tokens con Azure OpenAI sobre datos ficticios. En esa ejecución se registró consumo en 24 de 25 preguntas. Para presupuestar el piloto hace falta medir el volumen y el consumo en uso representativo y aplicar la tarifa del despliegue elegido.

## En una diapositiva

| Coste al mes (escenario base) | Piloto · 20 | BK España · 541 | RBE · 1.300 |
|---|---:|---:|---:|
| Personas (mantenimiento y soporte) | 972 € | 1.945 € | 3.890 € |
| IA generativa (Azure OpenAI) | 2 € | 15 € | 37 € |
| Infraestructura | 13 € | 13 € | 25 € |
| **Total al mes** | **987 €** | **1.973 €** | **3.951 €** |
| Por restaurante y mes | 49,4 € | 3,6 € | 3,0 € |
| Puesta en marcha (una vez) | 3.182 € | 6.365 € | 12.730 € |

- **El coste son las personas, no la IA.** La IA es menos del 1 % del total en el escenario base y menos del 10 %
  incluso con el modelo grande y uso intensivo.
- **La IA entiende y redacta; las reglas y la estadística calculan; una persona decide.** El control del chat contrasta cifras e identificadores con las fuentes disponibles. Operaciones verifica el contexto y decide cómo actuar.
- **Se adopta por fases:** cuatro semanas en sombra con 20 locales, ocho con acción, y después BK España y el resto
  de marcas y países.

## 1. Quién hace qué

| La IA generativa | Se automatiza con reglas y estadística | Lo decide una persona |
|---|---|---|
| Entender la pregunta y elegir la herramienta de datos | Cargar datos, calcular lo esperado, detectar, medir euros, ordenar | Si la alerta es real |
| Redactar la explicación y la respuesta en lenguaje de negocio | Explicar con plantilla cuando no hay IA | Qué hacer y a quién llamar |
| — | Comprobar que cada cifra del texto coincide con la del motor | Umbrales y calendario de campañas |

La IA no ve la tabla de ventas: recibe solo la ficha de hechos de las alertas o la respuesta de una herramienta
([Arquitectura](ARQUITECTURA.md#cómo-está-hecho-hoy)). Sin clave o sin red, la app responde con plantillas.

## 2. Gobierno del dato

| Tema | Qué proponemos |
|---|---|
| **Dónde viven los datos** | En la suscripción de Azure de RBE (o su plataforma de datos). Nada sale de ella salvo las fichas que se envían a Azure OpenAI, que no se usan para entrenar modelos [5]. |
| **Permisos** | Tres papeles *(supuesto)*: analista de operaciones (todo, y cambia umbrales y calendario), responsable de zona (sus restaurantes), dirección (lectura). Claves solo en variables de entorno o Key Vault, nunca en el código. |
| **Conservación** | Ventas: la política de RBE. Alertas, valoraciones y anomalías: 25 meses, para comparar con el año anterior *(supuesto)*. Registro del chat: 90 días *(supuesto)*. |
| **Trazas** | Cada ejecución guarda versión del código, configuración y día analizado. Cada respuesta del chat guarda pregunta, herramientas usadas, tiempo, tokens y resultado del control de cifras. Cada alerta guarda quién la valoró y cómo. |
| **Quién valida** | El analista revisa a diario las alertas prioritarias y cada mes la precisión con las valoraciones. Los cambios de umbrales o de calendario pasan por revisión antes de usarse. |
| **Uso responsable de la IA** | No afirma causas ni hace previsiones, no se sale de los datos e ignora instrucciones que vengan dentro de los datos. Lo que dice la IA se marca como tal en la app. |

## 3. Costes: fórmula, supuestos y fuentes

**Coste al mes** = personas + IA + infraestructura. **Puesta en marcha** = días-persona × coste del día.

| Pieza | Fórmula | Valor | Origen |
|---|---|---:|---|
| Coste de una persona a jornada completa | salario bruto × (1 + cotización de empresa) | 35.726 € × 1,3065 = **46.676 €/año** (3.890 €/mes; 212 €/día con 220 días) | Salario medio de analista de datos en España [3]; cotización de empresa 30,65 % (contingencias comunes 23,60 + desempleo 5,50 + MEI 0,75 + FOGASA 0,20 + formación 0,60, sin accidentes de trabajo) [4] |
| Dedicación de mantenimiento | jornadas completas | 0,25 · 0,5 · 1 | *(supuesto)*: piloto, BK España, RBE con tres marcas y tres países |
| Puesta en marcha | días-persona | 15 · 30 · 60 | *(supuesto)*: conectar datos, calendario por provincia, despliegue y formación |
| Alertas prioritarias | restaurantes × 2,5 % × 30 días | 15 · 406 · 975 al mes | *(supuesto)*, del orden de lo que da la ejecución de prueba sobre los datos del reto |
| Preguntas al chat | usuarios × preguntas al día × 22 días laborables | 3 · 25 · 60 usuarios; 10 preguntas al día | *(supuesto)*: un usuario por cada 20–25 restaurantes |
| Tokens por pregunta | 2 vueltas con herramientas | 6.000 de entrada y 400 de salida | *(supuesto de dimensionamiento)*. El banco ficticio de Azure se documenta en [Uso responsable de la IA](USO_RESPONSABLE_IA.md). |
| Tokens por alerta redactada | una llamada | 1.200 de entrada y 250 de salida | *(supuesto)*. Falta una medición representativa de esta operación. |
| Precio de la IA (por millón de tokens, entrada / salida) | — | gpt-4o-mini 0,15 / 0,60 $ · gpt-4.1-mini 0,40 / 1,60 $ · gpt-4o 2,50 / 10 $ | Precios de pago por uso, despliegue Global Standard [1] [2] |
| Servidor de la app y del cálculo diario | plan B1 (1 núcleo, 1,75 GB) | 13,14 $/mes; RBE con el doble, 26,28 $ | [6]; el doble para RBE es *(supuesto)* |
| Almacenamiento y registros | — | 1 €/mes | *(supuesto)*: una ejecución deja unos 22 MB |
| Cambio | — | 1 € = 1,11 $ | Nivel del euro en octubre de 2026 [7] |

No hay más licencias: el código es nuestro y las librerías son libres (pandas, NumPy, scikit-learn). Si RBE prefiere
ejecutar el cálculo diario en Databricks, el trabajo dura minutos y cuesta del orden de 0,30 $ por DBU y hora [8],
unos pocos euros al mes *(supuesto)*.

### Tres escenarios (al mes)

| Escenario | Qué cambia | Piloto · 20 | BK España · 541 | RBE · 1.300 |
|---|---|---:|---:|---:|
| **Bajo** | gpt-4o-mini, 5 preguntas por persona y día, dedicación × 0,75 | 742 € | 1.474 € | 2.949 € |
| **Base** | gpt-4.1-mini, 10 preguntas, dedicación prevista | 987 € | 1.973 € | 3.951 € |
| **Alto** | gpt-4o, 25 preguntas, dedicación × 1,5 | 1.500 € | 3.167 € | 6.429 € |
| Solo la IA, de bajo a alto | | 0,3 – 28 € | 3 – 237 € | 7 – 570 € |

Al año, el escenario base sale a 11.845 € (piloto), 23.677 € (BK España) y 47.415 € (RBE), más la puesta en marcha.
El tiempo de quien revisa las alertas no es un gasto nuevo: sustituye a la revisión de informes que ya se hace. Con
10 minutos por alerta *(supuesto)* son 2, 68 y 162 horas al mes.

## 4. Plan de adopción

| Cuándo | Quién | Qué hace |
|---|---|---|
| Semana 0 | Analista de operaciones y TI | Conectar los datos, revisar el calendario por provincia, dar de alta la clave de Azure y los permisos. |
| Semanas 1–4 · en sombra | Analista de operaciones | Cada mañana a las 9:00 abre «Hoy», valora las alertas como útiles o no, sin actuar. Al final, precisión medida con esas valoraciones. |
| Semanas 5–12 · con acción | Analista y 2–3 responsables de zona | El analista asigna cada alerta prioritaria; el responsable de zona abre el detalle, llama al gerente y registra qué pasó. |
| Cada lunes | Dirección de operaciones | Abre «La red»: semana a semana, por marca y por región. |
| Mes 4 | BK España (541) | Se amplía a todos los responsables de zona si el piloto cumple: al menos 60 % de alertas útiles y 80 % revisadas en 24 h *(supuesto)*. |
| Mes 7 en adelante | RBE (1.300) | Popeyes y Tim Hortons, Portugal e Italia: su calendario, sus canales y una nueva calibración. |

## Fuentes

1. Amnic, *Azure OpenAI Pricing 2026*: precios de pago por uso Global Standard de GPT-4o, GPT-4o-mini y GPT-4.1-mini.
   <https://amnic.com/blogs/understanding-the-true-cost-of-azure-openai>
2. Azurespeed, *GPT-4.1 mini Azure Pricing*: 0,40 $ de entrada y 1,60 $ de salida por millón de tokens.
   <https://www.azurespeed.com/AzureAiModelPricing/Models/openai-gpt-4-1-mini>. Precio oficial de referencia:
   <https://azure.microsoft.com/pricing/details/azure-openai/> (calculadora de Azure, según región y contrato).
3. Indeed España, salario medio de *data analyst*: 35.726 € brutos al año (actualizado el 03/07/2026).
   <https://es.indeed.com/career/data-analyst/salaries>
4. Orden PJC/297/2026 de cotización a la Seguridad Social (BOE), y resumen de tipos de 2026 de Sage.
   <https://boe.es/buscar/pdf/2026/BOE-A-2026-7296-consolidado.pdf> ·
   <https://www.sage.com/es-es/blog/las-cotizaciones-a-la-seguridad-social-conceptos-bases-y-porcentajes/>
5. Microsoft, *Data, privacy, and security for Azure OpenAI Service*.
   <https://learn.microsoft.com/legal/cognitive-services/openai/data-privacy>
6. Microsoft Q&A (noviembre de 2025), App Service Basic B1 en Linux: 13,14 $/mes.
   <https://learn.microsoft.com/en-us/answers/a/12322935> · <https://azure.microsoft.com/pricing/details/app-service/linux/>
7. DailyForex, *EUR/USD comienza noviembre de 2026 cerca de mínimos* (mínimo de octubre en 1,1114).
   <https://es.dailyforex.com/forex-technical-analysis/2026/11/eurusd-comienza-noviembre-2026-cerca-de-minimos/251399>
8. Activepieces, *Azure Databricks Pricing: DBU Rates and Costs (2026)*: Jobs Compute a unos 0,30 $ por DBU y hora.
   <https://www.activepieces.com/blog/azure-databricks-pricing-dbu-rates-and-costs-2026.md>

Los precios de Azure cambian por región y contrato: antes de presupuestar, se confirman en la calculadora oficial.
