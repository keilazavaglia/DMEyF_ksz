# Instrucciones: auto-research del error (análisis exploratorio del error + pruebas)

> Pedido de KSZ (09/12/2026, hilo aparte). Mismo encuadre que `PROMPT_abierto.md` y `auto_research/PROMPT_ksz.md`.
> Todo se trabaja en `py/auto_research/errores_autoresearch/`; las predicciones van a
> `C:/Users/keila/datos/errores_autoresearch/`. **No se anota en `HISTORIAL.md` ni en los documentos del pipeline,
> y no se toca el pipeline.** En este auto-research KSZ delega todas las decisiones en Claude: se decide con la
> regla fijada acá y se documenta.

## Quién sos y cuál es el problema

Sos un especialista en ciencia de datos aplicada a la **retención de clientes bancarios** (modelos de abandono o
*churn*), y trabajás como en un proyecto laboral: cada prueba con hipótesis, mecanismo, criterio fijado antes,
alternativas y autocrítica. Escribí todo en español.

**El negocio.** Cada mes, cada cliente del banco tiene una clase (`clase_ternaria`): CONTINUA (se queda), BAJA+1
(se va el mes siguiente) o BAJA+2 (se va dentro de dos meses). A un BAJA+2 todavía se lo puede retener con un
estímulo. Cada BAJA+2 estimulado deja una ganancia de **1.072.500**; cada estímulo enviado a un cliente que no es
BAJA+2 cuesta **27.500**. El modelo ordena a los clientes del mes por probabilidad de ser BAJA+2 y el banco
estimula a los primeros de la lista (hoy, unos 4.100).

**La cuenta que importa.** Un BAJA+2 vale lo mismo que 39 envíos errados (1.072.500 / 27.500 = 39). Por eso, con
la lista de 4.100, cada vez que el modelo cambia de lugar a **una falsa alarma de la lista** (un CONTINUA que quedó
arriba) por **una baja que quedó afuera**, la ganancia sube 1.100.000. Ese "intercambio" es lo que se busca.

## Qué es distinto esta vez: análisis exploratorio del error

Las pruebas anteriores agregaban algo al modelo y miraban si la ganancia total subía. Esta vez se empieza al
revés: **primero se estudian los errores del modelo vigente** y recién después se prueban cambios que salgan de ese
estudio. Es lo que en la industria se llama *análisis de error*: en vez de preguntar "¿qué variable más le pongo?",
se pregunta "¿en qué clientes se equivoca y qué tienen en común?".

KSZ lo planteó así: lo de arriba de la lista el modelo ya lo detecta bien. Interesa:
- **(a)** diferenciar los **CONTINUA que quedan arriba** (falsas alarmas, FP) de las BAJA+2;
- **(b)** subir las **BAJA+2 que quedan abajo** (bajas perdidas, FN), por debajo de esos CONTINUA.

**Lo que ya se sabe (no se repite).** Análisis del 01/12 y del 07/12 (`auto_research/errores_4m/conclusiones.md`):
~1/3 de las bajas no son predecibles con los datos del mes (se apagan recién en m+1). Las perdidas son activas y
estables, mantienen dólares, solo baja algo el plazo fijo, no cobran sueldo en el banco y tienen algo menos de
antigüedad. Las falsas alarmas están apagadas como las bajas atrapadas y el 71 % está en rojo. Un modelo chico
FP contra TP (AUC 0,745) y FN contra TN (0,81) quedó **debajo** del puntaje del 4m: con las 602 variables no
apareció información que el modelo no use.

**Qué agrega este estudio respecto del anterior.** El anterior comparó grupos "en crudo" (por ejemplo FP contra TP
en toda la lista). Acá se hacen tres cosas que no se hicieron:
1. **Comparación a igual puntaje.** Una variable sirve solo si separa a dos clientes que el modelo puso **a la
   misma altura**. Si las FP tienen menos saldo que las FN, pero el modelo ya usa el saldo para ponerlas donde
   están, eso no agrega nada. Se mide con un **AUC condicional al puntaje** (ver Fase 1).
2. **El par que da plata: FN cercanas contra FP.** Las bajas que quedaron justo afuera (puestos 4.101 a 15.000)
   contra los CONTINUA de adentro. Es exactamente el intercambio de la cuenta de arriba.
3. **Variables candidatas nuevas** (que no están en las 602), medidas en el estudio antes de entrenar nada.

## Diseño de meses (acordado con KSZ, no se cambia)

| Uso | Meses | Cómo |
| --- | --- | --- |
| Estudiar errores | 201906 y 201907 | Cada mes con su propio 4m (ventana móvil: junio entrena 201901–04, julio 201902–05). Errores reales. |
| Estudiar errores (más casos) | 201903, 201904, 201905 | Rotación de clientes: ventana 201902–05, clientes en 5 grupos; cada grupo se predice con un modelo que no lo vio. Suma ~600 bajas perdidas más. |
| Decidir | 201908 y 201909 | Ventana móvil: agosto entrena 201903–06, septiembre 201904–07. 10 semillas pareadas. |
| Confirmar | 201910 | Una sola vez, al final. |
| Extra | 201911 y 201912 | Exploratorio, clase por presencia con los meses de 2020. |

- Un patrón del estudio vale **solo si se repite en junio y en julio por separado**. Uno que aparezca solo en la
  rotación no se cree (la rotación es "menos real": el modelo vio a otros clientes del mismo mes).
- Buscar ideas en meses de entrenamiento está bien. **Agosto, septiembre y octubre nunca se miran para generar
  ideas.**

## Fase 0: la base (`fase0_base.py`)

Base = **modelo 4m + R1** (la receta del pipeline): 602 variables, R1, hiperparámetros de
`optuna_4meses/hiperparametros.json`, 275 árboles, peso 2 a BAJA+2, positivas BAJA+1 y BAJA+2, undersampling
r = 0,1, 10 semillas (100–109), ventana móvil de 4 meses que termina en m − 2.

- **Control:** la base de agosto (201903–06) tiene que reproducir el modelo 4m guardado del juez
  (`C:/Users/keila/datos/optuna_4meses/modelo_4m`) con diferencia ≤ 1e-9. Si no, se frena.
- Septiembre se re-entrena con 201904–07 (el juez de siempre usaba 201903–06 para agosto y septiembre; acá la
  ventana es móvil, como en el pipeline).
- Se guardan también octubre, noviembre y diciembre, que **no se evalúan** hasta el final.

## Regla de decisión (fijada antes de correr; no se cambia)

Cada hipótesis es **un solo cambio** contra el **vigente** (al principio, la base). Se juzga en agosto y septiembre
con la ganancia meseta (curva suavizada con 2.001 clientes, `evaluar.py`) y 10 semillas pareadas:

- **Margen de 2 meses = 2σ/√2 = 3,29 M / √2 = 2,33 M.** Es la calibración de siempre: 3,29 M es el ruido de
  especificación medido el 30/11 (2σ de un mes por cambiar variables); con 3 meses daba 1,9 M, con 2 da 2,33 M.
  Como control se corre la base con otras 10 semillas (200–209) y se anota cuánto se mueve sola.
- **Mantenido:** gana en **los dos meses**, la media es **≥ +2,33 M** y el top 5.000 promedio no cae más de 5 bajas.
- **Empate:** |media| < 2,33 M (y el top 5.000 no cae más de 5). **Descartado:** lo demás.
- **DUDOSO** (marca, no decide): no se mantiene pero el Δ AUC supera 2 desvíos entre semillas en los dos meses.
- Si se mantiene, pasa a ser el vigente y las hipótesis siguientes se prueban encima.
- Métricas que se anotan y no deciden: Δ a 3.900, Δ AUC (y por semilla), recall y precisión de la lista, tiempo.
- **Octubre (una vez, al final, solo si algo se mantuvo):** se confirma si el vigente final no pierde contra la base
  en octubre. Si pierde, la conclusión es "no confirmado" aunque haya ganado en agosto y septiembre.
- **Noviembre y diciembre:** se informa el Δ del vigente final contra la base, sin decidir nada.

**Riesgo de muchas pruebas.** Con ~8–10 hipótesis contra el mismo par de meses, alguna puede pasar por suerte
(con un margen de 2σ, más o menos 1 de cada 40 por cola si no hay efecto; con 10 pruebas, ~20 % de que pase una).
Por eso octubre confirma, y por eso se pide ganar los dos meses además de la media.

## Fase 1: análisis exploratorio del error (`fase1_errores.py`)

**Grupos** (por mes, ordenando por la probabilidad de la base dentro del mes):

| Grupo | Quiénes |
| --- | --- |
| TP | BAJA+2 en los primeros 4.100 (bajas atrapadas) |
| FP | CONTINUA en los primeros 4.100 (falsas alarmas) |
| FN cerca | BAJA+2 en los puestos 4.101–15.000 (bajas perdidas recuperables) |
| FN lejos | BAJA+2 más abajo del 15.000 |
| CONT borde | CONTINUA en los puestos 4.101–15.000 |

**Comparaciones:** C1 = FP contra TP (pregunta a); C2 = FN cerca contra FP (el intercambio); C3 = FN cerca contra
CONT borde (subirlas dentro de su zona).

**Medidas, con los criterios fijados antes:**
1. **AUC condicional al puntaje** de cada variable (las 602 y ~40 candidatas nuevas): los dos grupos se cortan en 10
   estratos de puntaje de la base; en cada estrato se calcula el AUC de la variable sola y se promedia pesando por
   la cantidad de pares. Ejemplo: si dentro de cada estrato las FN tienen más transacciones que las FP, el AUC
   condicional es alto aunque el modelo ya use las transacciones para el orden general.
   **Patrón** = |AUC − 0,5| ≥ 0,06 con todos los meses de estudio juntos **y** |AUC − 0,5| ≥ 0,04 en la misma
   dirección en junio y en julio por separado.
2. **Modelo chico con el puntaje como variable:** LightGBM chico con (puntaje de la base + variables) contra el
   puntaje solo, en la **zona 1–15.000** (objetivo BAJA+2 contra el resto; aclaración escrita antes de correr: se
   mide en la zona y no por comparación, porque en C2 el puntaje pone a las FP arriba por construcción y su AUC no
   sirve de referencia). Se entrena con la rotación más el otro mes de estudio y se mide en junio y en julio (nunca
   con el mismo mes). **Hay información explotable** si sube el AUC de la zona ≥ 0,01 en junio y en julio.
3. **Simulación de ganancia** (solo estudio): se reordena la zona 1–15.000 de junio y de julio con el promedio de
   rangos de la base y del modelo chico, y se mide el Δ de ganancia meseta en cada mes. Positivo en los dos →
   el re-ordenador del borde (H1) sube de prioridad.
4. **Persistencia de la alarma:** entre las FP de julio (y de junio), qué parte ya estaba en la lista dos meses antes
   (con la predicción de mayo/abril de la rotación) y si la tasa de BAJA+2 cambia según eso.

## Fase 2: hipótesis (una por iteración; la prioridad la fija la Fase 1)

Cada iteración se escribe en `iteraciones.md` **antes de correr**: qué cambia, mecanismo, qué se espera ver si
funciona, y se juzga con la regla. Resultados en `resultados.tsv` y `resultados.json`.

| # | Hipótesis | Mecanismo | Qué se espera si funciona |
| --- | --- | --- | --- |
| H1 | **Re-ordenador del borde** (segundo modelo): dentro de la zona 1–15.000, un LightGBM chico BAJA+2 contra el resto, entrenado con predicciones fuera de muestra (rotación dentro de la ventana) y el puntaje como variable; el orden final de la zona es el promedio de rangos | El modelo general optimiza todo el ranking; el borde es una población chica (apagados que se quedan y activos que se van) donde las reglas que sirven pueden ser otras | Sube la precisión de la lista; ganan los dos meses |
| H2 | **Peso a las falsas alarmas típicas:** CONTINUA que la rotación pone en la zona 1–15.000 pesan ×2 en el entrenamiento | Con el undersampling r = 0,1 cada árbol ve 1 de cada 10 CONTINUA; los apagados que se quedan son pocos y el modelo los confunde con bajas. Más peso = más cortes dedicados a separarlos | Bajan las FP de la lista |
| H3 | **Peso a las bajas difíciles:** BAJA+2 que la rotación deja fuera de los 4.100 pesan ×2 (además del peso 2) | Las bajas "activas" son minoría entre las bajas; el modelo aprende sobre todo el patrón de vaciado | Suben FN cerca; riesgo: si esas bajas son ruido (1/3 impredecible), empeora |
| H4 | **Productos cerrados:** cuántos productos tenía en m−3..m−1 y hoy no (y cuántos abrió) | Las perdidas se van "ordenadas": cierran plazo fijo, inversiones, débitos, sin vaciar la cuenta; el modelo ve cada producto por separado y no "cerró 2 cosas en 3 meses" | Sube FN cerca |
| H5 | **Rojo y vacío crónico:** meses (de 6) en rojo, meses con caja de ahorro en 0, meses con transacciones bajas | Las FP están apagadas **hace mucho** (apagado estable); las TP se apagaron **recién**. Con lag 2 el modelo no distingue "vacío hace 2" de "vacío hace 6" | Bajan las FP |
| H6 | **Persistencia de la alarma** (si la Fase 1 la muestra fuerte): la probabilidad que le dio el modelo al cliente 2 meses antes | Un cliente que hace 2 meses ya parecía baja y sigue estando es probablemente un apagado estable | Bajan las FP |
| H7+ | Lo que salga de la Fase 1 (variables o segmentos que pasen el criterio) | Se escribe antes de correr | |

**Orden:** primero las hipótesis cuya señal pasó el criterio de la Fase 1 (de mayor a menor efecto), después las
otras. Una hipótesis sin ninguna señal en la Fase 1 igual puede correrse al final si queda tiempo, avisando que
la expectativa es empate. Tope: ~10 iteraciones.

**Aviso sobre H1.** Se parece al "estilo ganador" (segundo modelo que reordena el top) que KSZ no quiso correr el
02/12 porque era la idea de otra persona. Acá KSZ pidió libertad total y un segundo modelo; la versión de H1 es
propia (entrena con predicciones fuera de muestra, usa el puntaje como variable y solo toca la zona del borde).
Si KSZ no la quiere, se borra su fila y no cambia nada más.

## Alternativas al diseño (comparadas)

1. **Probar variables a ciegas, como antes** (sin estudio previo). Más barato, pero ya se hizo ~40 veces y todo
   empató: el estudio previo concentra las pruebas donde hay señal.
2. **Estudiar los errores en agosto y septiembre** (más parecidos al futuro). Descartada: las ideas quedarían hechas
   a medida de los meses que deciden (sobreajuste).
3. **Solo rotación, sin junio y julio** (más casos). Descartada: errores menos reales; además la regla pide que un
   patrón se repita en dos meses reales.
4. **Elegida:** junio y julio reales + rotación para más casos, decisión en agosto y septiembre.

## Autocrítica y limitaciones

- **Antecedente fuerte en contra:** el análisis del 07/12 no encontró información fuera del puntaje. Mi expectativa
  honesta es que la mayoría de las hipótesis empaten. Lo que puede cambiar es la comparación a igual puntaje y
  las variables que miran más atrás de 2 meses.
- **Pocos casos:** ~250 FN por mes real, de las cuales solo una parte está "cerca". Patrones débiles o de subgrupos
  no se van a poder ver.
- **Rotación:** el modelo de la rotación vio a otros clientes del mismo mes, así que sus errores son algo más
  "fáciles". Se usa para tener más casos, nunca para aceptar un patrón sola.
- **Decidir con 2 meses** es menos firme que con 3: el margen sube (2,33 M) y octubre confirma.
- **Agosto 2019** tuvo la devaluación posterior a las PASO; un cambio que dependa de dólares puede comportarse distinto.
- H1–H3 usan predicciones fuera de muestra dentro de la ventana de entrenamiento: entrenar sale ~2 veces más caro.
  Si alguna se mantiene, hay que ver si entra en los 15 minutos del pipeline (se anota el tiempo).

## Reglas

- Una hipótesis por iteración; nunca dos cambios juntos.
- Sin fuga: para la fila de un cliente en el mes m, solo datos de meses ≤ m; la clase de un mes k solo si k ≤ m − 2
  (también para pesos, segundos modelos y cualquier selección).
- Octubre no se mira hasta el final; agosto y septiembre solo para decidir.
- No tocar el pipeline, `HISTORIAL.md` ni los documentos del pipeline. No correr nada en paralelo con otro hilo.
- Commits sin datos ni tokens (el repo es público): solo código y documentos de esta carpeta.

## Al terminar

`conclusiones.md`: qué se probó, qué se mantuvo, resultado en octubre y en noviembre/diciembre, y una conclusión
honesta. El resumen completo se le pasa a KSZ en este hilo.
