# Diseño del pipeline productivo (competencia 2)

Documento vivo: se corrige cada vez que decidimos algo. Lo decidido va en la sección 2 con fecha; lo que falta
decidir, en la sección 3. Lo hecho y probado se anota además en `HISTORIAL.md` (sección 4).

Rama git: `pipeline`. Carpeta: `py/pipeline/`. Creado: 06/12/2026.

---

## 1. Qué pide la cátedra y cómo lo cubrimos

**Consigna** (`py/Consigna pipeline.txt`) y la clase de presentación (`pipeline-competencia-2.html`):

- Estrategias y modelos definidos **solo con 201901–201912** (201912 no tiene clase). Se puede reentrenar mes a mes
  dentro del límite de tiempo.
- Entrada: `input/<yyyymm>.csv`, separador coma, con encabezado, sin clase. **Cada archivo se procesa una sola vez.**
- Al menos **dos modelos o estrategias**; se entrega **una sola recomendación** por cliente; las demás se comparan en
  el reporte.
- **15 minutos por mes**, desde que se copia el archivo hasta que están **la salida y el reporte actualizado**.
- Salida: `output/churn_<yyyymm>.csv` con `numero_de_cliente`, `probabilidad`, `enviar` (1/0) + campos opcionales.
- Reporte acumulativo que se actualiza con cada mes.
- Antes de la clase: probado con 202001 a 202006 y repo en GitHub con README. En clase: 202007, 202008, 202009.
- La clase propone dos pipelines: **entrenamiento** (offline, puede tardar horas: "fábrica de modelos") y
  **producción** (≤ 15 min, rápido, repetible, "no sorprender"). Todo lo pesado va en entrenamiento.

**Cómo nos evalúan (40 % de la competencia 2) y qué mostramos para cada criterio** (KSZ, 06/12):

| Criterio | Qué miran | Qué mostramos |
|---|---|---|
| Calidad de los scores | Curvas de ganancia y recomendaciones de 202007–09 | Ganancia y AUC reales de cada estrategia por mes (cuando se conoce la clase, a M−2), curva de ganancia, estabilidad entre meses |
| Exploración | Originalidad de las estrategias y su justificación | Tres estrategias con una pregunta cada una (sección 5) y la historia de lo probado (auto-research) |
| Medición | Calidad del reporte y de sus métricas | Tablero con los meses anteriores: al cargar julio se ve cómo dio mayo; ventana de los últimos 6 meses (sección 8) |
| Industrialización | Proceso claro, fácil de reemplazar una parte, que todo el equipo lo opere | Un comando, pasos con nombre, configuración en un archivo, README, reanudación, alertas (secciones 4 y 9) |

**Dónde nos apartamos de lo que sugiere la clase (aviso):**
- La clase sugiere entrenar 201901–10, validar la búsqueda en 201911 y comparar estrategias en 201912. Con los datos
  que tenemos eso no se puede: la clase de 201911 necesita 202001 y la de 201912 necesita 202002. Nosotros elegimos con
  julio, agosto y septiembre 2019 (juez de 3 meses, 10 semillas pareadas) y dejamos octubre 2019 reservado.
- En producción **reentrenamos** cada mes (S1 y S3). La clase dice "producción no optimiza": no optimizamos (los
  hiperparámetros están fijos desde 2019), solo reentrenamos con la ventana móvil, que la consigna permite.

---

## 2. Decisiones tomadas

| Fecha | Decisión | Por qué |
|---|---|---|
| 06/12 | Se usa la **estructura del pipeline de Jaqui** (`pipeline_c2`: orquestador, pasos que se reanudan, chequeos, respaldo, reloj por semilla) con **nuestras estrategias** | Su ingeniería está más completa; nuestro modelo está mejor probado (`COMPARACION_PIPELINE_JAQUI.md`) |
| 06/12 | **Tres estrategias**: S1 principal (4m + R1 reentrenado), S2 (4m + R1 congelado), S3 sombra (baseline + R1 + ÷ mediana) | Sección 5 |
| 06/12 | **Sin** respaldo "modelo del mes anterior" | A KSZ no le gusta; S2 cumple ese rol |
| 06/12 | La sombra también repara las rotas (R1) | KSZ: "la sombra tiene que arreglar los rotos también" |
| 06/12 | Re-ajustar la sombra con 4 meses queda para **después** de probar la productiva | KSZ |
| 06/12 | ~~La historia se carga de a un mes desde 201901~~ → **corregido**: 2019 se carga **de una vez con `setup`**, como Jaqui (201911 sin BAJA+2, 201912 sin clase); lo que entra de a un mes por `input/` es **2020**, y lo larga KSZ | KSZ (segunda respuesta del 06/12): "lo que dije que iba a cargar desde enero es 2020" |
| 06/12 | **Nada frena el mes por datos**: ids ilegibles → cuarentena con alerta grave; repetidos → la primera fila; filas de otro mes → se descartan con aviso. Solo frena lo que hace imposible predecir (nombre inválido, archivo repetido, falta un mes anterior o una columna clave) | KSZ: "no quiero que se frene con nada, tiene que correr" |
| 06/12 | **Rotas con la regla de Jaqui** (un solo valor para todos los clientes, cuando en 2019 variaba en ≥ 50 % de los meses) y **su reparación** (valor del mes anterior ya reparado, sin tope de meses). Nuestro detector queda en puntos a revisar (sección 6) | KSZ: "dejá la de Jaqui por ahora, porque vamos a probar meter meses rotos" |
| 06/12 | Sin Optuna en el pipeline (era de Jaqui, offline, 5,5 h). Re-búsqueda con meses de 2020: punto a revisar | KSZ de acuerdo |
| 06/12 | Este documento es la fuente única del diseño | KSZ |
| 06/12 | Se arranca **desde el código de Jaqui** (copiado sin cambios en el commit b4b6878) y se adapta | KSZ |
| 06/12 | Se queda **su dashboard (Streamlit)** tal cual; después vemos si se modifica | KSZ. DuckDB 1.5.6 y Streamlit 1.68 instalados en el `.venv`; Windows los deja importar (probado 06/12) |
| 06/12 | **Corte fijo 4.100** envíos para las tres estrategias; la alarma de corte solo avisa | KSZ |
| 06/12 | **Ensamble rodante: afuera** | Empató (+0,2 M); S2 cubre el respaldo |
| 06/12 | **S2 con 201906–201909**. 201907–201910 se prueba después de tener la primera productiva | KSZ |
| 06/12 | **S3 corre** cada mes; se mira qué pasa con el tiempo | KSZ: "la sombra por ahora corramos a ver qué pasa" |
| 06/12 | Mínimo de semillas y qué hacer si no alcanza el tiempo: **se decide después de medir en vivo** cargando de a un mes | KSZ |

---

## 3. Decisiones abiertas (las decide KSZ)

Recomendación primero. Cuando se decida, pasa a la sección 2.

**Estado al 06/12:** decididas 1, 2, 3, 5 y 6 (ver sección 2). La 4 se decide después de medir tiempos en vivo.
La 7 quedó resuelta por la carga de 2019 con `setup` (2019 no predice; se mantiene el backtest de 201911 y 201912 en
`train`). El texto de abajo queda como registro de lo que se propuso.

1. **Corte.** Recomendado: **N fijo 4.100** para las tres estrategias (medido con el 4m en 2019, jul–sep; 3.900 empata,
   −0,36 M). La alarma (N óptimo fuera de 1.950–7.800 dos meses seguidos) **solo avisa** en el reporte, no cambia el
   corte. En 2020 (exploratorio) la mediana de los últimos 3 óptimos perdió −2,8 % contra el fijo. Alternativa: 3.900.
2. **Ensamble rodante.** Recomendado: afuera (empató, +0,2 M; con S2 ya no hace falta como respaldo).
3. **Meses de S2.** Recomendado: **201906–201909**, así octubre 2019 queda limpio y S2 puede ser la medición única del
   modelo final en octubre. Alternativa: 201907–201910 (más reciente, pero gasta octubre).
4. **Si S1 no llega a 10 semillas en el tiempo.** Recomendado: con ≥ 5 semillas predice con las que tenga y avisa;
   con < 5, la salida la escribe S2.
5. **Herramientas.** Recomendado: pandas + pyarrow (nuestro código ya verificado) y reporte en CSV + HTML generado
   dentro de los 15 min. Alternativa: DuckDB + Streamlit como Jaqui (no están en el `.venv`; Windows puede bloquear sus
   `.pyd`, como pasó con sqlalchemy; habría que probarlo primero).
6. **S3 dentro del reloj.** Recomendado: corre después de escribir la salida y dentro de los 15 min; si un mes no
   entra, se saltea con alerta (la salida nunca espera a la sombra). Se aparta un poco de "la sombra siempre corre".
7. **Qué se hace al cargar los meses de 2019** (nuevo, 06/12). Recomendado: 201901–201912 solo cargan, chequean,
   calculan clases y variables (≈ 30 s por mes); **no predicen**, salvo el backtest de 201911 y 201912 (para tener
   ganancia real desde que llega 202001). Con la ventana de 4 meses, S1 podría predecir desde 201908, pero eso
   incluye octubre (reservado) y agosto–septiembre (el juez con el que elegimos): no informa nada nuevo.
   Alternativa: predecir 201908–201912 para que el tablero arranque con más meses (avisando que agosto y septiembre
   no son independientes y que se gasta octubre).

---

## 4. Arquitectura (de Jaqui, adaptada)

```
pipeline/
├── main.py                  un comando: setup | train | run | dashboard | dag
├── orchestrator.py          qué pasos tiene cada flujo y qué pasa si uno falla
├── config/                  configuración (rutas relativas; se pisan con JSON o variables de entorno)
├── ingestion/               leer el CSV, controlarlo, guardarlo en la historia, calcular clases
├── quality/                 columnas, tipos, rotas (regla de Jaqui), vacíos, PSI
├── features/                receta de variables de cada estrategia (la MISMA función en 2019 y en producción)
├── strategies/              S1, S2, S3: meses de train, hiperparámetros, semillas, corte
├── modeling/                LightGBM: entrenar una semilla, guardar y leer modelos
├── evaluation/              ganancia, AUC, curvas, métricas cuando se conoce la clase
├── dashboard/               tablero Streamlit (el de Jaqui, por ahora sin cambios)
├── storage/                 escrituras atómicas, base SQLite (corridas, alertas, métricas)
└── DISENO_PIPELINE.md       este documento
```
(Nombres de carpetas en inglés, como en el código de Jaqui, para no romper sus importaciones.)
Los datos (`store/`, `input/`, `output/`) quedan **fuera de git**.

**Flujos:**
- `setup --historia <crudo>` (una vez): carga 201901–201912, clases, perfil y rotas, y guarda las variables de cada
  mes de cada receta (como Jaqui, que dejaba las variables para `train`).
- `train` (offline, una vez): entrena S2 y hace el backtest de 201911 y 201912. Sin Optuna: los hiperparámetros ya
  están fijados (4m y baseline).
- `run` (producción, cada mes de 2020 que se copia a `input/`): los pasos de la sección 7.

**Qué pasa si algo falla:** los problemas de datos **no** detienen el mes (se corrige o se aparta, con alerta). Solo
se detiene lo que hace imposible predecir: nombre que no es un mes, archivo ya procesado, falta m−1 o m−2, falta una
columna clave, ninguna fila con id legible. Una estrategia que falla no detiene la corrida (si es S1, la salida la
escribe S2); un error del código deja el mes en "error" con el detalle.
Cada paso guarda lo que produce: relanzar sigue desde donde quedó. Toda escritura es atómica (temporal + renombre).

---

## 5. Estrategias

Comunes: LightGBM binary, positivas = BAJA+1 y BAJA+2, undersampling por árbol r = 0,1, **10 semillas 100–109**
(promedio de probabilidades), deterministic.

| | **S1 · principal** | **S2 · congelada** | **S3 · sombra** |
|---|---|---|---|
| Pregunta que responde | Nuestra mejor receta | ¿Sirve reentrenar cada mes? | ¿Una receta distinta (base + inflación) aguanta mejor 2020? |
| Variables | 602: 152 + lag 1 y 2 + delta 1 y 2 relativos de los 73 montos | Igual que S1 | 760: 152 + lag 1 y 2 + delta 1 y 2 absolutos; montos ÷ mediana del mes |
| Rotas | valor del mes anterior | igual | igual (antes de dividir por la mediana) |
| Hiperparámetros | 4m: 163 hojas, lr 0,0227, min_data 183, ff 0,487, bf 0,907, 275 árboles | Igual que S1 | Baseline: 24 hojas, lr 0,0140, min_data 45, ff 0,634, bf 0,768, 505 árboles |
| Peso BAJA+2 | 2 | 2 | 1 |
| Entrena con | m−5 … m−2 (4 meses, móvil) | Una sola vez con 2019 (decisión abierta 3) | m−5 … m−2 |
| Rol | Escribe la salida | Respaldo de S1; predice en segundos | Comparación en el reporte |
| Tiempo por mes (PC de KSZ) | ≈ 4,6 min | segundos | ≈ 3,5 min |

---

## 6. Historia, variables y variables rotas

**2019 con `setup`** (decisión del 06/12, como Jaqui): se lee el archivo crudo una vez y:
1. Cada mes se guarda **crudo** en `store/historia/crudo/<m>.parquet`, con las columnas y tipos del esquema congelado
   (los mismos que se exigen a 2020) y los ids controlados igual que en 2020. El crudo no se modifica nunca.
2. Clases por presencia. Con 2019 solo: **201911 sabe quién es BAJA+1 pero no BAJA+2** (se completa al entrar 202001)
   y **201912 no tiene clase** (se completa con 202002). La `clase_ternaria` del crudo se ignora.
3. **Perfil** de cada mes (valores distintos, % vacío, % con valor ≠ 0), referencia de rotas y del PSI (201901–201910).
4. **Rotas** de cada mes con la regla de Jaqui y capa **reparada**.
5. Se arman y **guardan las variables** de cada mes de cada receta: `store/features/<receta>/<m>.parquet`. Un mes de
   2020 hace lo mismo al entrar; para m solo hacen falta las capas reparadas de m−1 y m−2. Cada mes se calcula una vez.

Si cambia la receta de una estrategia, el pipeline se detiene en vez de mezclar variables viejas y nuevas (guarda la
receta junto a los archivos, como Jaqui).

**Rotas (regla de Jaqui, decisión del 06/12):** una variable está rota en m si tiene **un solo valor para todos los
clientes** (todo 0, todo igual o todo vacío) y en 2019 tuvo más de un valor en al menos la mitad de los meses.
Aparte, la alerta de **faltantes inesperados** (vacíos 10 puntos por encima del máximo de 2019) **solo avisa**.

**Reparación (la de Jaqui):** cada rota toma el valor del mismo cliente en el mes anterior, ya reparado, así que si
sigue rota se arrastra el último valor sano **sin tope de meses**; cliente sin mes anterior: vacío. Se aplica antes
de lags, deltas y la división por la mediana. (Nuestra R1 del auto-research era igual pero con tope de 4 meses; en el
código es `MAX_CHAINED` en `features/build.py`.)

**Puntos a revisar después (KSZ, 06/12):**
- **Nuestro detector de perfil** (calibrado con 2019 en el auto-research, código en `quality/profile.py`, sin usar):
  rota si el % de clientes con valor ≠ 0 cae por debajo del 2 % de su nivel normal (mediana de los últimos 6 meses
  sanos) y ese nivel es ≥ 1.000 clientes. Ve roturas parciales ("casi nadie con valor") que la regla de Jaqui no ve.
  Idea: usar las dos (rota si la marca cualquiera) y calibrar en 2019 un umbral más bajo contando falsas alarmas,
  con cuidado de no "reparar" caídas reales de 2020 (pandemia).
- **Vacíos de golpe** (por ejemplo 40 % de clientes con la variable vacía): hoy solo avisan. Idea: regla aparte que
  repare cliente por cliente (solo a quien le vino vacío y el mes anterior tenía valor).
- **Simulacros de meses rotos** (KSZ quiere probar meter meses rotos): `tools/make_inputs.py --romper`.
- **Alerta de PSI con ruido** (KSZ, 06/12): compara contra 201901–201910, así que en 2020 salta todos los meses con
  casi las mismas 14–15 variables (ya en 201912 eran 15). Cinco no cuentan: `tmobile_app` y `cmobile_app_trx`
  (vacías hasta 201906 en la referencia) y `Visa_fultimo_cierre`, `Master_fultimo_cierre`, `Master_Fvencimiento`
  (días del calendario). Idea: excluirlas y comparar los montos contra el mes anterior (o ÷ mediana), así la alerta
  marca cambios reales y no la inflación acumulada. La corrección de montos por inflación NO se reabre: perdió en
  2019 y en 2020 (exploratorio 202004–09: mediana −4,0 M, percentil −9,7 M, IPC −2,4 M por mes); S3 (÷ mediana) es
  el control en vivo.
- **Rota importante: reparar vs reentrenar sin ella** (KSZ, 06/12). Si una variable importante (top de S1) viene
  rota, ¿conviene repararla con el mes anterior (como hoy) o reentrenar ese mes sin esa columna, para que los árboles
  usen variables relacionadas? Prueba propuesta: romper a propósito una variable top en 2019 (juez jul–sep) y comparar
  las dos opciones. Referencia: R1 +3,6 M y vacío −4,1 M en 2020; la rotura inducida previa (2 variables) no tuvo
  fuerza para decidir.
  Idea (KSZ, 06/12): usar "reentrenar sin la variable rota" como estrategia de comparación (baseline) en los meses
  con una rota importante, porque reparar con el mes anterior puede tapar la señal de baja de los clientes que justo
  ese mes dejaron de usar algo (se les copia el valor de cuando todavía lo usaban). Costo: un modelo más por mes
  (~4–5 min); decidir si entra en el tiempo después de medir 202001–06 (febrero tardó 12,2 min).
  Cambio de modelo en el mismo mes por calidad del dato (KSZ, 06/12: "que justo sea mucho mejor el otro porque
  rompieron muchas cosas"). Regla a evaluar: si ese mes vienen rotas varias variables del top 20 de S1 (umbral a
  calibrar, por ejemplo ≥3), la lista la manda un modelo reentrenado ese mes sin las rotas (segunda opción: la sombra).
  Ventaja frente a esperar el resultado: se decide con el dato del mes, sin los 2 meses de demora de la clase.
  S2 no protege, porque predice con los mismos datos rotos. Calibración: romper a propósito 1, 3 y 5 variables top en
  2019 (juez jul–sep, semillas pareadas) y medir desde cuántas rotas conviene cambiar.
- **Campeón y retador por desempeño medido** (opción, sin implementar; KSZ, 06/12). S1 manda por defecto. Un retador
  (S2 o S3) pasa a mandar solo si le gana a S1 en 3 meses medidos seguidos por más de 1,9 M de media, y vuelve S1 si
  el retador pierde 2 meses seguidos. El reporte muestra cada mes quién manda y por qué. Límites: se entera 2 meses
  tarde y con 6 meses de 2020 probablemente no se active nunca. Por eso no reemplaza a la regla de calidad del dato,
  que actúa el mismo mes.
- **Dispersión entre semillas en el tablero** (KSZ, 06/12). Respuesta directa a "¿es estable?" (consigna: calidad de
  scores, curvas de ganancia y estabilidad). Por mes y estrategia: ganancia a 4.100 y corte óptimo de cada semilla
  sola (rango y desvío), además del promedio de las 10. Hoy se guarda solo el score promedio, pero los modelos de cada
  semilla quedan guardados (store/modelos), así que se puede calcular también para los meses ya corridos, prediciendo
  de nuevo con cada semilla y midiendo cuando llega la clase (m+2). Costo de cómputo chico (predecir, no entrenar).
- **Nueva S3: sombra con hiperparámetros buscados con 4 meses** (KSZ, 09/12: "vamos a usarla como nueva s3"; se
  aplica con la próxima tanda de cambios, el código todavía no cambió). Misma metodología que el Optuna de S1
  (train 201901–04 → valida 201906, 50 intentos, 5 mejores re-medidos con 5 semillas), receta de la sombra sin
  cambios. Detalle y script: `auto_research/sombra_optuna_4m/` (commits `445d75e`, `9cfea87`, `99b5b27`).
  - Qué cambiar: `strategies/s3_sombra/params.json` (y el comentario de `recipe.py`): **num_leaves 115**
    (antes 24), **learning_rate 0,01457** (0,01396), **min_data_in_leaf 85** (45), **feature_fraction 0,4335**
    (0,6338), **bagging_fraction 0,7151** (0,7681), **num_rounds 342** (505). Valores exactos en
    `auto_research/sombra_optuna_4m/hiperparametros.json`.
  - Juez 2019 (10 semillas pareadas): contra la sombra vieja **+6,4 M de meseta por mes** (+10,8 / +6,6 / +1,9 M,
    gana los 3 meses); contra S1 (4m + R1) **−7,2 M** de meseta y −8,1 M a 4.100 (la vieja: −13,6 M y −15,4 M).
    Sigue siendo testigo: no le gana a S1 (semilla contra semilla, 3 de 30).
  - Al aplicarlo: la búsqueda se hizo con R1 (reparación con tope de 4 meses) y el pipeline usa la de Jaqui (sin
    tope); en 2019 da casi lo mismo, pero conviene un control corto. Con 115 hojas (antes 24) la S3 tarda más:
    en el juez 2019 tardó ~1,5 veces lo de la vieja (830 s contra 554 s, 10 semillas); medir el mes completo contra el límite de 15 min.

- **`--force` y archivos que fallan** (KSZ, 09/12: "anotame esto del force... lo voy a tener que tener a mano").
  Comportamiento actual (código, sin cambios): el archivo se registra como procesado solo al cerrar el mes, por su
  SHA-256; si falla en `leer_archivo` no queda nada y alcanza con reemplazarlo y correr `run`; si falla después de
  `agregar_a_historia`, el mes queda en la historia con el archivo viejo y reemplazarlo pide `--force` (borra
  variables, scores, predicciones, métricas, curvas e importancias del mes); reintentar el mismo archivo retoma sin
  `--force`. `run` frena en el primer archivo que falla y nunca reescribe un mes si ya hay uno posterior. Revisar:
  si conviene que el tablero muestre el comando exacto a correr cuando un mes falla, y si el freno por "mes
  posterior" necesita una salida de emergencia. Machete de comandos: README, "Comandos de operación".

**Cómo se ven las rotas** (pedido de KSZ, 06/12): en el reporte de cada mes, la lista de rotas del mes, cuántos
clientes se repararon, si alguna está entre las 20 variables más importantes de S1 (en ese caso la alerta es grave,
idea de Jaqui), y la tabla mes × variable de las rotas de toda la historia.

---

## 7. Un mes en producción (`correr`)

Reloj: desde que se lanza hasta salida + reporte. Orden:

1. Leer y controlar el archivo (sección 9). Los problemas de datos se corrigen o se apartan con alerta; solo se
   detiene si es imposible predecir (sección 4).
2. Guardar el mes en la historia y recalcular clases (se completa m−2).
3. **Medir** lo que cada estrategia mandó para m−2 (ganancia, AUC, curva), ahora que se conoce la clase.
4. Perfil, rotas y variables del mes (sección 6).
5. **S1** entrena y predice con reloj por semilla (no empieza una semilla si al terminar quedarían menos de 2 min de
   margen). Si falla o no llega (decisión abierta 4), predice S2.
6. **Escribir `output/churn_<m>.csv`** y controlar su formato.
7. **S2** predice (segundos). **S3** entrena y predice (decisión abierta 6).
8. Actualizar el **reporte**. Fin del reloj.

---

## 8. Reporte y tablero

Pedido de KSZ (06/12): **ver los meses anteriores**. Al cargar julio se ve cómo dio mayo (la clase de mayo se conoce
con julio). Mostrar **los últimos 6 meses**.

**Lo que se sabe el día que llega el mes (sin clase):** cuántos se contactan, suma de probabilidades (alarma: saltó
×2,6 en 202006 con rotas), rotas y reparadas, columnas faltantes o sobrantes, vacíos raros, PSI, coincidencia entre
las listas de S1, S2 y S3, tiempo de cada paso y si entró en 15 min, quién escribió la salida.

**Lo que se sabe dos meses después (con clase):** ganancia real de cada estrategia al corte usado, ganancia máxima de
la curva y su N, % de la máxima que se logró, AUC, precisión y recall en la lista, BAJA+2 del mes, y la alarma de
corte (N óptimo fuera de 1.950–7.800 dos meses seguidos).

**Vista acumulada:** tabla mes × estrategia con todo lo anterior y una fila por mes; S1 contra S2 (¿sirve reentrenar?)
y S1 contra S3 mes a mes.

**Pendiente de diseño:** validación adversarial como alarma de drift.

---

## 9. Cuestiones productivas

| Tema | Qué se hace |
|---|---|
| `numero_de_cliente` | Probado 06/12: DuckDB convierte `4.8e+07` a 48000000 bien, así que el código de Jaqui **no** pierde ese cliente. `ingestion/ids.py` (lo usan 2019 y 2020): notación científica → entero, con aviso si el id no estaba el mes anterior; vacío, texto o decimales → la fila va a `store/cuarentena/<m>.csv` con alerta grave y el mes sigue; repetidos → la primera fila, alerta grave. Jaqui descartaba esas filas en silencio |
| Salida | `numero_de_cliente` como entero, nunca en notación científica; se relee y se controla después de escribirla |
| Control del CSV | Nombre `<yyyymm>.csv`; archivo ya procesado (por su contenido); meses en orden; faltan m−1 o m−2; filas de otro mes; repetidos; columnas que faltan (se crean vacías, alerta) o sobran (se ignoran, alerta); valores no numéricos; vacíos inesperados; PSI |
| Montos | Lista **fija** de los 73 montos de 2019 en un archivo (hoy se reconocen por el prefijo `m`, y una columna nueva entraría sola) |
| Rutas | Relativas a la carpeta del pipeline; se cambian con JSON o variables de entorno. Ninguna ruta `C:/Users/keila`, ninguna importación de `auto_research/` |
| Código de variables | Se copian nuestras funciones al pipeline y una prueba compara el resultado con el código de investigación |
| Tiempo | ≈ 9–10 min en la PC de KSZ con las tres. En una VM no está medido |
| Windows / VM | Debe correr en los dos (pathlib, nada que dependa de bash) |

---

## 10. Pruebas

1. **Prueba rápida del circuito** (2 semillas, pocos árboles; minutos): que todo el camino funcione.
2. **Carga de 2019 con `setup`** y control de las variables contra el código de investigación
   (`tests/comparar_investigacion.py`, con las rotas que marcó el pipeline).
3. **Simulacros de fallas**: variable rota, columna que falta, dos meses en un archivo, id en notación científica.
4. **Punta a punta 202001–202006** con 10 semillas (≈ 1 h; la lanza KSZ).

---

## 11. Registro de cambios de este documento

- 06/12/2026: primera versión (revisión de cuestiones productivas, pedidos de KSZ del 06/12).
- 06/12/2026: respuestas de KSZ (corte 4.100, S2 201906–09, dashboard de Jaqui, sombra corre, rodante afuera);
  librerías instaladas; corrección sobre `4.8e+07` en DuckDB.
- 06/12/2026: segunda ronda de KSZ: 2019 con `setup` (no de a un mes; de a un mes es 2020), nada frena el mes por
  datos (ids a cuarentena), rotas y reparación de Jaqui, nuestro detector y los vacíos de golpe a puntos a revisar,
  sin Optuna. Decisión 7 resuelta.
- 09/12/2026: punto a revisar sobre `--force` y archivos que fallan; machete de comandos en el README.
