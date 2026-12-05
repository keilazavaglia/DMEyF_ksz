# Optuna con ventana larga (tarea 6, condicional): plan y regla (fijados ANTES de correr)

Fecha: 05/12/2026. Pedido de KSZ: "agrega que si es necesario hacer la búsqueda con 8 meses".

## Cuándo corre

**Solo si gana alguna ventana larga:**
- la variante `ventana6` del re-chequeo con el modelo 4m (2019, regla vigente) queda "mantenido", **o**
- 3b (hiperparámetros de Jaqui con 10 meses, 202001–04) gana con la regla del 2 × 2 (media ≥ +2,7 M por
  mes a 3.900 y gana ≥ 3 de 4 meses contra el 73 + R1 con 4 meses).

Si ninguna gana, no se corre y se anota por qué: una búsqueda larga cuesta horas, y sin señal de que más
meses ayuden no hay qué afinar.

## Por qué 5 meses y no 8

Con 8 meses de train (201901–08) la validación sería 201910, que está reservado. Con 7 (201901–07 → 201909),
la búsqueda usa julio como train y septiembre como validación, y no queda ningún mes de juez limpio. Con
**5 meses (201901–05 → 201907)** quedan **agosto y septiembre** sin usar por la búsqueda (ni como train ni
como validación). Se pierde largo de búsqueda para ganar un juez honesto.

## Hipótesis y mecanismo

- **Hipótesis:** con más meses de train, el óptimo de hiperparámetros se corre a un modelo más grande (más
  hojas, menos min_data_in_leaf, más aprendizaje total), y ese modelo con ventana larga le gana al modelo 4m
  con 4 meses.
- **Mecanismo:** más BAJA+2 en el train permiten hojas apoyadas en menos clientes sin aprender ruido, lo que
  vuelve aprendibles patrones más finos del tope de la lista.
- **Qué la refutaría:** que la búsqueda con 5 meses elija algo parecido al modelo 4m, o que el modelo largo
  empate o pierda en agosto y septiembre.

## Diseño

- **Receta:** la del modelo 4m (73 + R1: 602 variables, R1, peso 2 a BAJA+2, r = 0,1, objective binary). Solo
  cambian los hiperparámetros y la ventana.
- **Búsqueda:** el mismo procedimiento de `optuna_4meses` (mismo espacio, 50 intentos, TPE semilla 12345,
  LightGBM semilla 17, early stopping 100 por AUC, objetivo = ganancia meseta; los 5 mejores re-medidos con
  5 semillas 100–104 y se elige el mejor promedio; árboles = best_iteration del elegido), con train
  **201901–201905** y validación **201907**.
- **Juez:** "modelo largo" = hiperparámetros elegidos + la ventana más larga disponible:
  - agosto 2019: train 201901–06 (6 meses);
  - septiembre 2019: train 201901–07 (7 meses).

  Contra el **modelo 4m con 4 meses** (predicciones guardadas del juez de siempre: train 201903–06 para
  agosto y septiembre). 10 semillas 100–109 pareadas.
- **Control de reproducción:** el modelo 4m corrido con este código, semilla 100, tiene que reproducir la
  semilla 100 guardada (≤ 1e-9). Si no, se frena.

## Regla (fijada antes)

Δ = ganancia meseta del modelo largo − la del modelo 4m, por mes.
- **Mantenido:** gana los 2 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.

AUC y métricas estándar como siempre. Marca **"revisar" (DUDOSO)** si no queda mantenido pero el Δ AUC
supera 2 desvíos entre semillas en los 2 meses.

**Si sale "mantenido", el pipeline NO se cambia solo:** se informa y decide KSZ. La adopción del modelo 4m
en el pipeline sigue como estaba.

## Complemento exploratorio (2020, no decide)

Hiperparámetros largos con ventana de **10 meses** en 202001–04, contra el modelo 4m con 4 meses en los mismos
meses (las dos con la receta 73 + R1 y 10 semillas). Ganancia a 3.900, máximo de la curva y AUC.

## Limitaciones y autocrítica

- La búsqueda usa 5 meses, menos que los 7–8 pedidos, para dejar dos meses de juez limpios.
- Solo 2 meses de juez (agosto y septiembre): más ruido que el juez de 3 meses.
- Las ventanas del juez (6 y 7 meses) son más cortas que la de producción que se discute (10). Si gana con 6–7,
  es una señal a favor de 10, no una prueba.
- 201901 no tiene lags/deltas y 201902 no tiene lag 2. En ventanas que empiezan en 201901, parte del train
  tiene la historia incompleta.
- El modelo largo y el modelo 4m difieren en dos cosas a la vez (hiperparámetros y ventana): si gana, no
  separa cuál de las dos lo explica. El re-chequeo `ventana6` (modelo 4m con 6 meses) sirve de referencia
  parcial para eso.
- 2020 es exploratorio según la consigna.

## Tiempo estimado

Búsqueda ~40–60 min, re-medición ~10 min, juez ~20–40 min, complemento 2020 ~1–2 h.
