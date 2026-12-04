# Optuna con 4 meses sobre el 73 + R1: plan y regla (fijados ANTES de correr)

Fecha: 04/12/2026. Pedido de KSZ: "lo que no tengo es ver cómo funciona esto con hiperparámetros de 4 meses.
Eso es lo que tengo que hacer ahora". Oficial (2019, juez de siempre).

## Por qué

Los hiperparámetros del 73 salen de la iteración 7 (`iteraciones/007/optimizar.py`): Optuna por ganancia
entrenando con **2 meses** (201903–04) y validando en 201906, **sobre el baseline** (sin deltas relativos,
sin peso 2 a BAJA+2, sin R1). El modelo real entrena con **4 meses** y con otra receta. Nunca se volvieron a
buscar.

## Hipótesis y mecanismo

- **Hipótesis:** con 4 meses de train (el doble de datos), el óptimo es un modelo más grande (más hojas,
  menor min_data_in_leaf y/o más aprendizaje total = learning_rate × árboles). Ese modelo ordena mejor el
  tope de la lista y gana en el juez.
- **Mecanismo:** con más BAJA+2 en el train, cada hoja puede apoyarse en menos clientes sin aprender ruido,
  así que los patrones de baja más finos pasan a ser aprendibles. Con 2 meses Optuna tenía que elegir un
  modelo prudente (min_data_in_leaf 138).
- **Qué la refutaría:** que Optuna con 4 meses elija algo parecido al 73, o que el modelo elegido empate o
  pierda en el juez. En ese caso el 73 ya estaba en la meseta, como sugirió el "Optuna de forma" del 03/12.

## Diseño (un solo cambio contra el 73 + R1: los hiperparámetros)

- **Receta:** el 73 + R1 exacto, armado con `tanda_seis/correr.leer_ventana('vigente', ...)`: 602 variables,
  R1 (rotas detectadas con `detectar_rotas(201909)`, causal), positivas BAJA+1 + BAJA+2, peso 2 a BAJA+2,
  undersampling por árbol r = 0,1 (`parametros_lgb` del 73). Clase por presencia (`rotura_inducida.clases_2019`).
- **Búsqueda:** train **201901–201904** → valida **201906** (respeta m − 2).
  - Copia de `iteraciones/007/optimizar.py` cambiando solo los meses y la receta: mismo espacio
    (num_leaves 8–256 log, learning_rate 0,01–0,3 log, min_data_in_leaf 20–5000 log, feature_fraction 0,1–1,
    bagging_fraction 0,2–1), 50 intentos, TPE semilla 12345, semilla de LightGBM 17, hasta 3000 árboles con
    early stopping 100 por AUC de BAJA+2 en 201906, objetivo = ganancia meseta de BAJA+2 en 201906
    (`evaluar.evaluar`).
  - **Re-medición de los 5 mejores** (agregado a la it. 7): cada uno de los 5 mejores intentos se reentrena
    con 5 semillas (100–104) y su best_iteration. Se mide la ganancia meseta en 201906 de la predicción
    promediada de las 5 semillas, y se elige el mejor. Motivo: con 1 semilla la búsqueda elige con ruido
    (03/12, Optuna de forma: +11,4 M en junio y −0,95 M en el juez).
  - **Árboles del modelo final** = best_iteration del intento elegido. Como en el 73, que usa el
    best_iteration interno (400). Busca con 4 meses y entrena con 4, así que no hace falta escalar.
- **Juez (el de siempre):** julio (train 201902–05), agosto y septiembre (train 201903–06, un solo modelo),
  10 semillas 100–109, pareado contra el vigente guardado en `C:/Users/keila/datos/tanda_seis/vigente`
  (73 + R1, mismas semillas). Junio no se usa en el juez, así que julio queda limpio.

## Regla (la vigente del juez, sin cambios; `tanda_seis/correr.juzgar`)

Δ = ganancia meseta del nuevo − la del vigente, por mes.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.

Además se informan, sin que decidan: Δ a 3.900 envíos, AUC, BAJA+2 en los primeros 5.000, y los
hiperparámetros encontrados contra los del 73 (hojas, min_data_in_leaf, learning_rate, árboles,
learning_rate × árboles).

**Métricas que informan pero no deciden** (pedido de KSZ, 04/12 23:50, fijado antes de cualquier resultado):
por mes y en promedio, Δ ganancia meseta y a 3.900, Δ ganancia máxima de la curva (no depende del corte),
% de la máxima a 3.900, recall y precisión a 3.900, BAJA+2 del mes, AUC de cada lado y **Δ AUC pareado por
semilla** (media y desvío entre las 10 semillas, como medida del ruido).
**DUDOSO, revisar con KSZ:** la variante no queda "mantenida" (empata o pierde en ganancia) pero en los 3
meses el Δ AUC (predicción promedio de las 10 semillas) es mayor que 2 × el desvío entre semillas del Δ AUC
pareado. No se adopta sola; se mira con KSZ. La regla de ganancia sigue decidiendo.
Vale igual para los re-chequeos posteriores.

**Control de reproducción (antes de comparar):** el 73 + R1 corrido con este script con la semilla 100 tiene que
dar lo mismo que la semilla 100 guardada del vigente (`datos/tanda_seis/vigente`), diferencia ≤ 1e-9 en los 3
meses. Si no, se frena todo. También se verifica que el objective sea binary (cross_entropy o lambdarank
apagarían el undersampling por árbol).

**Nombre:** el elegido se llama **modelo 4m**.

**Si gana (mantenido):** re-chequeo con el modelo nuevo, una prueba por vez y con el plan escrito antes:
peso 2 contra peso 1, ventana 4 contra 6, lag 3, deltas de todas contra relativos. Si empata, el 73 queda y
las pruebas anteriores siguen valiendo.

## Alternativas consideradas

1. **Train 201902–05 → valida 201907, juez solo agosto y septiembre.** Usa meses con lags completos, pero el
   juez pierde julio (2 meses en vez de 3, más ruido). Descartada.
2. **Usar los hiperparámetros de Jaqui** (intento 54, 8 meses, por AUC). No busca nada, pero están
   afinados para otra receta y por AUC. Queda como prueba 3a en `exploratorio_2020/comparacion_jaqui`
   (2020, exploratorio).
3. **Esta:** búsqueda propia por ganancia, mismo tamaño de train que el modelo real, juez de 3 meses.

## Limitaciones y autocrítica

- **201901 no tiene lags ni deltas** (201812 no existe) y 201902 no tiene lag 2. Una cuarta parte del train de
  la búsqueda tiene la historia vacía, a diferencia del juez. Puede empujar un poco la búsqueda hacia
  modelos que se apoyan menos en lags. Es el precio de dejar julio limpio.
- Elegir con un solo mes (junio) sigue siendo ruidoso. La re-medición con 5 semillas lo reduce, pero no lo
  elimina (ruido de especificación, maldición del ganador).
- 50 intentos en un espacio de 5 dimensiones no garantizan el óptimo, solo uno bueno.
- Si gana, varias decisiones tomadas con el modelo chico (peso 2, ventana 3/4/6, variables que perdieron)
  podrían cambiar. Se re-chequean después, empezando por el peso 2 y la ventana, no todas.

## Tiempo estimado

Búsqueda: 1–3 h (depende del tamaño de los modelos que pruebe). Re-medición: 10–30 min. Juez: 0,5–1,5 h.
Lo corre Claude, en serie, sin nada en paralelo.
