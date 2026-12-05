# Optuna con ventana larga (tarea 6): resultado (05/12/2026)

Plan y regla: `plan.md` (commit `8964a5c`, antes de correr). Corrió porque 3b (hiperparámetros de Jaqui con
10 meses) ganó con la regla del 2 × 2 en 2020. Números: `resultado.json`, `complemento_2020.csv`,
`optuna_trials.csv`, `remedicion.csv` (los CSV, ignorados por git); log: `log.txt`. Duró 1 h 51 min.

**Control:** el modelo 4m corrido con este código (semilla 100, agosto) = la semilla 100 guardada (diferencia 0).

## Hiperparámetros encontrados (búsqueda con 5 meses: 201901–05 → 201907)

| | Modelo 4m | **Modelo largo** | Jaqui (intento 54) |
|---|---|---|---|
| num_leaves | 163 | **138** | 252 |
| min_data_in_leaf | 183 | **568** | 42 |
| learning_rate | 0,0227 | **0,0132** | 0,0146 |
| árboles | 275 | **686** | 1.054 |
| lr × árboles | 6,3 | **9,1** | 15,4 |
| feature_fraction | 0,49 | **0,14** | 0,65 |
| bagging_fraction | 0,91 | 0,76 | 0,86 |

Con 5 meses, Optuna **no** eligió un modelo de hojas chicas como el de Jaqui. Eligió más aprendizaje total
(lr × árboles 9,1) con hojas todavía más prudentes (min_data 568) y muy pocas variables por árbol (14 %). Los
5 finalistas (54 a 141 hojas, min_data 344 a 829) dan lo mismo en julio: otra meseta.

## Juez (2019: agosto con 6 meses de train, septiembre con 7; contra el modelo 4m con 4 meses; 10 semillas)

| | Agosto | Septiembre | Media |
|---|---|---|---|
| Δ ganancia meseta | −7,98 M | +1,79 M | **−3,10 M** |
| Δ a 3.900 | −4,4 M | +4,4 M | 0,0 |
| Δ máx. curva | | | −2,27 M |
| Δ BAJA+2 en los primeros 5.000 | | | −3,0 |
| AUC largo / 4m | 0,9154 / 0,9143 | 0,9156 / 0,9123 | Δ +0,0022 |
| Δ AUC (2 desvíos entre semillas) | +0,0011 (0,0025) | +0,0033 (0,0023) | |

**Resultado según la regla: DESCARTADO** (pierde agosto y la media es −3,1 M). No es DUDOSO: el AUC sube en los
2 meses, pero en agosto no supera los 2 desvíos.

## Complemento 2020 (exploratorio, no decide): modelo largo con 10 meses contra modelo 4m con 4 meses

| Mes | Modelo 4m (v4) a 3.900 | Largo (v10) a 3.900 | Δ | AUC 4m / largo |
|---|---|---|---|---|
| 202001 | 264,6 | 261,3 | −3,3 | 0,9403 / 0,9403 |
| 202002 | 34,7 | 34,7 | 0,0 | 0,9515 / 0,9504 |
| 202003 | 164,5 | 162,3 | −2,2 | 0,9440 / 0,9465 |
| 202004 | 187,6 | 183,2 | −4,4 | 0,9317 / 0,9328 |
| **Total** | **651,2** | 641,3 | **−9,9** | |

Tampoco gana en 2020. Tiempo de entrenamiento con 10 meses: ~10 min por mes (contra ~4,3 del modelo 4m).

## Lectura y decisión

- **El modelo largo buscado por nosotros no gana**, ni en 2019 (descartado) ni en 2020. No se cambia nada: el
  modelo 4m sigue como principal.
- La ventaja de "ventana larga" que mostró 3b viene de **ese** modelo grande en particular (hojas de 42
  clientes, 1.054 árboles), no de "más meses" en general. Nuestra búsqueda por ganancia con 5 meses no
  encuentra ese tipo de modelo, y el juez de 2019 no muestra que más meses ayuden.
- Limitaciones (del plan): búsqueda con 5 meses (no 7–8), juez de solo 2 meses, ventanas del juez (6–7) más
  cortas que 10, y 2020 exploratorio.
