# Cinco pedidos de KSZ contra el modelo 4m + R1: plan y regla (fijados ANTES de correr)

Fecha: 09/12/2026. Pedido de KSZ (por el coordinador): (1) montos en dólares, (2) hiperparámetros no probados con
Optuna + canaritos, (3) recencia, (4) revisión sin correr de pruebas con mejor AUC y no mejor ganancia,
(5) Random Forest para seleccionar variables. Aclaraciones de KSZ en el hilo: los canaritos "pueden reemplazar
la búsqueda de Optuna", "usalo para hiperparámetros si se puede"; "hacelo con criterio... cada hiperparámetro
depende de otros que ya tenemos... el undersampling también puede afectar".

Oficial (2019). **No se toca el pipeline.** Todo corre **en serie** (una corrida por vez, la PC tiene 12 núcleos).
**Octubre 2019 no se mira.** El punto 4 no corre nada: está en `revision_auc.md`.

## Juez y regla (la de siempre, sin cambios)

- Referencia: **modelo 4m + R1**, predicciones guardadas en `C:/Users/keila/datos/optuna_4meses/modelo_4m`
  (10 semillas 100–109). Plantilla: `auto_research/rechequeo_4m/correr.py` (control de reproducción incluido:
  la referencia corrida con el script nuevo, semilla 100, tiene que dar diferencia ≤ 1e-9; si no, se frena).
- Julio (train 201902–05), agosto y septiembre (train 201903–06, un modelo), 10 semillas pareadas.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5. **Empate:** |media| < 1,9 M.
  **Descartado:** lo demás. Métricas que informan y no deciden: Δ a 3.900, Δ ganancia máxima, AUC y Δ AUC
  pareado por semilla, marca DUDOSO (`optuna_4meses.correr.informe`).
- **Muchas comparaciones (9 variantes):** con 9 tiradas, alguna puede pasar el margen por suerte. Por eso, lo que
  salga "mantenido" se **re-juzga con otras 10 semillas (110–119)** antes de proponerlo; si ahí no vuelve a ganar
  los 3 meses con media ≥ +1,9 M, queda empate. El tiempo por mes (15 min) también decide si algo entra.

## Prueba 1 — Montos en dólares

- **Hipótesis:** expresar los montos en dólares hace comparables los meses de la ventana y el mes a predecir
  (en 2019 el peso se devaluó: blue 38 a fin de enero, 63 a fin de agosto), y eso mejora la punta de la lista.
- **Mecanismo:** un árbol corta por umbrales ("saldo < X"). Dentro de un mes, dividir por un número no cambia
  nada (el orden es el mismo). Lo que cambia es: (a) al juntar 4 meses en el train, el mismo umbral significa lo
  mismo en dólares en todos los meses; (b) el umbral aprendido en marzo–junio se aplica a agosto/septiembre, con
  el salto de la devaluación del 12/08/2019 (PASO); (c) los lags y deltas pasan a medir cambios en dólares
  (un saldo en pesos quieto en agosto es una caída en dólares de ~19 %).
- **Serie (pedido de KSZ: blue o CCL, no el oficial):** **dólar blue, venta, valor del último día de cada
  mes**, de Bluelytics (`https://api.bluelytics.com.ar/v2/evolution.json`, serie diaria pública; sumas de agosto
  verificadas). Tabla completa (blue y oficial A3500 del BCRA, `com3500.xls`, para comparar) en
  `cotizacion_2019.csv`:

  | Mes | Blue fin de mes | Blue promedio | Oficial A3500 promedio |
  |---|---|---|---|
  | 2018-12 | 40 | 38,5 | 37,9 |
  | 2019-01 | 38 | 39,0 | 37,4 |
  | 2019-02 | 39 | 38,4 | 38,4 |
  | 2019-03 | 44 | 41,3 | 41,4 |
  | 2019-04 | 46 | 44,3 | 43,2 |
  | 2019-05 | 46 | 46,0 | 44,9 |
  | 2019-06 | 44 | 45,1 | 43,8 |
  | 2019-07 | 45 | 43,8 | 42,5 |
  | 2019-08 | 63 | 54,4 | 52,7 |
  | 2019-09 | 61 | 61,3 | 56,5 |

- **Por qué fin de mes y no promedio ni principio:** el dataset es una foto al cierre de cada mes (`foto_mes`):
  los saldos (cuentas, cajas, plazos fijos, deuda de tarjeta), que son la mayoría de los montos, se miden ese día,
  así que el dólar de ese día es el que dice cuánto valen. Los consumos del mes se van haciendo durante el mes
  (para ellos el promedio sería más justo), pero usar dos cotizaciones mezclaría dos ideas en una prueba. El
  principio de mes corresponde a la foto del mes anterior. Donde más importa es agosto: el blue pasó de 47 a 63
  con las PASO (12/08); el promedio (54) queda a mitad de camino de un salto que todos los saldos de fin de mes
  ya tienen. **Por qué blue y no CCL:** hay serie diaria pública y gratuita del blue; en 2019 el blue y el CCL se
  movieron casi juntos (la brecha con el oficial era chica hasta el cepo del 01/09/2019). El dataset no trae
  tipo de cambio.
- **Diseño (un cambio):** después de R1 (igual que la referencia) y antes de armar lags y deltas, cada monto
  (misma regla de prefijo que el pipeline: `m…`, `Visa_m…`, `Master_m…`) del mes x se divide por el promedio
  de x. Supuesto: todos los montos del archivo están en pesos (incluido `mcaja_ahorro_dolares`).
- **Qué la refutaría:** empate o pérdida. **Antecedente:** deflactar por mediana (−1,8), percentil (−6,6) e
  IPC (−2,6) no ganó sobre el 69; el IPC es la más parecida (un número por mes). Diferencia: el dólar salta
  fuerte en agosto (+24 %), el IPC sube parejo. Por eso agosto/septiembre son los meses donde debería verse.
- **Limitación:** el deltas relativos ya absorben buena parte de la inflación; el juez ve un solo salto de
  devaluación (agosto).

## Prueba 2 — Hiperparámetros no probados y canaritos

### 2a. Optuna con los nuevos junto con los que interactúan

Pedido de KSZ: buscar con criterio, porque los hiperparámetros dependen unos de otros y del undersampling.
- **Por qué no "de a uno sobre la receta fija":** `lambda_l2` y `min_sum_hessian_in_leaf` frenan las hojas
  chicas, igual que `min_data_in_leaf`: si se agregan con `min_data_in_leaf` fijo en 183, Optuna no puede
  cambiar uno por otro. `lambda` y `min_gain_to_split` hacen más chico el aporte de cada árbol, así que
  interactúan con `learning_rate` y la cantidad de árboles. Y con r = 0,1 cada árbol ve ~10 % de los CONTINUA:
  `min_data_in_leaf` y `min_sum_hessian` cuentan filas (y su peso) **del árbol**, no del total, así que su
  escala depende del undersampling.
- **Diseño:** misma búsqueda que el modelo 4m (`optuna_4meses`, train 201901–04 → valida 201906, objetivo
  ganancia meseta, early stopping 100 por AUC, hasta 3000 árboles, re-medición de los 5 mejores con 5 semillas),
  pero con **10 dimensiones: las 5 del 4m + 5 nuevas**:
  `lambda_l1` 1e-3–100 (log), `lambda_l2` 1e-3–100 (log), `min_gain_to_split` 0–2, `min_sum_hessian_in_leaf`
  1e-3–100 (log), `max_delta_step` 0 (apagado) o 0,1–5 (log). **100 intentos** (el doble, por las dimensiones),
  el primero es el modelo 4m con las nuevas en su valor por defecto (punto de partida conocido).
  r = 0,1 queda fijo (decisión de la consigna); por eso las escalas de min_data/hessian se buscan con él puesto.
- **Antecedente:** it. 11 (λ1, λ2, min_gain con 75 intentos, receta vieja) −4,3 M. Diferencias: receta 4m,
  ventana 4, re-medición con 5 semillas y juez de 3 meses.

### 2b. dart (aparte de Optuna)

dart no admite early stopping (los árboles viejos cambian de peso), así que no entra en la búsqueda anterior.
Una variante: modelo 4m con `boosting = dart`, `drop_rate` 0,1, `skip_drop` 0,5 (los de LightGBM) y el doble de
árboles (550, porque dart diluye cada árbol). **goss no se repite:** reemplaza el undersampling (son
incompatibles) y ya perdió en la it. 67 (−3,2 M).

### 2c. Canaritos

**Lo que se dijo en clase (canaritos asesinos):** la versión de la cátedra usa **zLightGBM**, un LightGBM
modificado (núcleo C++ compilado aparte) con el parámetro `canaritos = n`: las primeras n columnas son ruido y
el árbol **nunca corta por ellas** (si el mejor corte es un canarito, ese nodo no se abre), así que se puede
entrenar un modelo muy libre (`min_data_in_leaf` 0, muchas hojas) y el ruido pone el freno. Eso **no se puede
hacer con el LightGBM común** (no tiene forma de "matar" un nodo por la variable elegida), y compilar zLightGBM
en la PC necesita un compilador C++ que no está instalado y Windows bloquea bibliotecas nuevas (como pasó con
sqlalchemy). Se puede compilar en la VM de la materia (Linux, que es para lo que está hecho). **Decide KSZ.**
Además, en el repo de otro alumno que lo usó, después de los canaritos **igual corrieron Optuna** (sobre
árboles, hojas y min_sum_hessian): reemplaza la búsqueda de la regularización, no la de todo.

**Lo que se corre en la PC (LightGBM común): selección de variables con canaritos**, versión más robusta que
las it. 6 y 16 (que usaron una semilla y cortaban por el máximo canarito, y perdieron):
- En el train de cada ventana del juez (nunca con meses del juez): 602 variables + 120 canaritos (20 %, ruido
  uniforme), modelo 4m, 3 semillas. Puesto por gain (1 = la mejor); corte = media − 1 desvío del puesto de los canaritos
  (una variable queda si está mejor que ~84 % de los canaritos) en al menos 2 de las 3 semillas; con gain 0 no queda.
- **2c-i:** modelo 4m solo con las variables que quedan (mismos hiperparámetros).
- **2c-ii:** variante literal de clase: queda solo lo que está por encima del **mejor** canarito (2 de 3).
- **Qué la refutaría:** empate o pérdida. Si empata con menos variables, es una palanca de tiempo (como el 95 %).

## Prueba 3 — Recencia (menos peso a los meses viejos)

- **Antecedente (corrección al pedido):** "meses recientes × 0,8" ya se probó sobre el 73 + R1 (tanda de seis,
  04/12): −2,27 M, **descartado** (no empate: pasó el margen por 0,37 M), sobre todo julio (−4,7).
- **Hipótesis:** el cliente que se va hoy se parece más al que se fue el mes pasado que al de hace 4 meses.
- **Mecanismo:** peso por fila = peso de clase × factor^(meses hasta el más nuevo de la ventana).
- **Dos variantes contra el 4m:** factor 0,8 (re-chequeo con el modelo nuevo; pesos 1 / 0,8 / 0,64 / 0,51) y
  0,9 (más suave: 1 / 0,9 / 0,81 / 0,73).
- **Limitación:** la ventana es de 4 meses; si el factor no importa, dentro de 4 meses hay poco para descontar.

## Prueba 5 — Random Forest para seleccionar variables

- **Hipótesis:** un RF (muchos árboles independientes, cada uno con pocas variables al azar) mide la utilidad de
  las variables de otra forma que el boosting; sacar las que el RF dice inútiles le quita ruido al 4m.
- **Diseño:** en cada ventana del juez, RF de LightGBM (`boosting = rf`, 300 árboles, 255 hojas, min_data 100,
  `feature_fraction_bynode` 0,2, mismo undersampling r = 0,1) entrenado con los 3 primeros meses de la ventana;
  **importancia por permutación** en el 4.º mes (50.000 clientes al azar con todos los BAJA+2): cuánto baja el
  AUC al mezclar cada variable, 2 repeticiones. Quedan las que bajan el AUC (media > 0). Después, modelo 4m
  con esas variables entrenado con los 4 meses.
- **Antecedente:** RF en ensamble fue peor (otro grupo, −2,4 M); esto no ensambla, solo elige variables.
- **Limitación:** variables muy correlacionadas se reparten la importancia por permutación (mezclar una no baja
  el AUC porque la otra la reemplaza) y pueden salir las dos.

## Prueba 6 (agregada el 09/12, 12:11, antes de correrla) — Percentil del mes SIN sacar el nominal

Pedido de KSZ ("Agregalo"), pendiente de la lista de ideas de otros grupos.
- **Hipótesis:** el percentil del mes (puesto del cliente entre 0 y 1 en cada monto) es inmune a la inflación y a
  la devaluación; junto al nominal, el modelo puede elegir cuál usar en cada corte.
- **Diseño (un cambio):** modelo 4m + 73 columnas nuevas = percentil dentro del mes de cada monto del mes actual
  (después de R1; vacío queda vacío; sin lags ni deltas del percentil). Todo lo demás igual. Regla de siempre.
- **Antecedente:** el percentil **reemplazando** al nominal perdió −6,6 M (2019, sobre el 69) y −9,7 M por mes
  (2020 exploratorio). Acá no se saca nada: si empata, el percentil no agrega información nueva a los árboles
  (que ya cortan por orden dentro del mes); donde podría servir es al juntar meses de la ventana.
- **Limitación:** dentro de un mes el percentil ordena igual que el nominal, así que para un árbol es casi
  redundante; lo único nuevo es la comparación entre meses. Esperable: empate.

## Prueba 7 (agregada el 09/12, 12:12, antes de correrla) — Delta en log de los montos, al lado del relativo

Aprobada por KSZ ("Si").
- **Hipótesis:** la variación porcentual medida en log ordena mejor los cambios bruscos que el delta relativo actual.
- **Mecanismo:** el delta relativo (x − x_ant) ÷ |x_ant| queda **vacío cuando el mes anterior es 0** (empezar a
  usar algo no se ve) y explota con bases chicas (de 1 a 1.000 = +99.900 %). El delta en log con signo,
  slog(x) − slog(x_ant) con slog(x) = signo(x) · log(1 + |x|), existe con ceros y negativos (descubierto, saldos
  negativos), es simétrico (vaciar la cuenta y volver a llenarla dan lo mismo con signo opuesto) y comprime lo
  extremo. Así "pasar a 0" y "salir de 0" quedan con un valor medible.
- **Diseño (un cambio):** modelo 4m + 146 columnas: delta en log a 1 y 2 meses de los 73 montos (después de R1).
  Los deltas relativos actuales se quedan. Vacío si falta el mes anterior. Regla de siempre.
- **Antecedentes:** deltas absolutos en pesos al lado del relativo (it. 32: −1,5 M, empate), forma simétrica de los
  conteos (it. 46: −3,8 M). Es la misma familia: esperable empate.
- **Limitación:** para un árbol, el delta en log y el relativo ordenan casi igual cuando el mes anterior no es 0;
  lo nuevo está casi todo en los casos con 0 o negativos.

## Orden y tiempos estimados (en serie)

| # | Qué | Tiempo aprox. |
|---|---|---|
| 0 | Control de reproducción del 4m | 3 min |
| 1 | Dólares | 10 min |
| 3 | Recencia 0,8 y 0,9 | 20 min |
| 2c | Canaritos (selección + 2 variantes) | 25 min |
| 5 | RF (selección + juez) | 25 min |
| 2b | dart | 25 min |
| 2a | Optuna 10 dimensiones (100 intentos + re-medición + juez) | 90 min |
| | **Total** | **~3 h 20 min** |

Lo más largo va al final, para tener resultados de lo rápido antes.

## Alternativas consideradas

1. **Optuna solo con las 5 nuevas y el resto fijo:** más rápido (menos dimensiones) pero ignora las
   interacciones que señaló KSZ. Descartada.
2. **Juez con 5 semillas para ir más rápido:** la mitad del tiempo, pero el ruido entre semillas sube y el margen
   de 1,9 M deja de valer. Descartada.
3. **zLightGBM en la VM:** la versión fiel de canaritos asesinos. Queda como opción para KSZ (ver 2c).

## Autocrítica

- El 4m está en meseta (más de 20 pruebas en empate). Lo más probable es que todo empate; el valor está en
  cerrar preguntas con evidencia.
- La prueba de dólares y la de IPC miden casi lo mismo; esperar empate.
- Optuna con 10 dimensiones y 100 intentos sobre un solo mes de validación (junio) puede elegir un intento con
  suerte; la re-medición con 5 semillas lo atenúa, no lo elimina.
- Las selecciones de variables (2c, 5) dependen de las semillas de selección; con 3 semillas y "2 de 3" es más
  estable que antes, pero sigue habiendo azar.
