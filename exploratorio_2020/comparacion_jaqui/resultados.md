# Comparación con Jaqui: 73 + R1 en 202001–04 y tiempo de ventana de 10 meses (04/12/2026, exploratorio 2020)

Script: `correr_r1.py`. Log: `log.txt`. Las tablas CSV (`resultados_r1.csv`, `tiempos_10_meses.csv`) quedan
ignoradas por git, así que los números van acá. Predicciones en `C:/Users/keila/datos/comparacion_jaqui/`.

## Receta y controles

- 73 + R1 "nominal", sin cambios (`exploratorio_2020/inflacion/correr.py`): ventana m−5..m−2, 10 semillas
  100–109, R1 antes de lags y deltas, 400 árboles.
- **Control:** 202004 reproduce la predicción nominal guardada (diferencia máxima 1,1e-16).
- El oráculo empieza en 201911. Para entrenar 202001–03 (y la ventana de 10 meses) hace falta la clase de
  201905–201910, que se calcula por presencia en la historia, como en el pipeline del ensayo. Se verificó
  antes que la presencia coincide exacto con el oráculo en todos los meses comunes (201911–202007).

## Tarea 1: ganancia real (millones; +1.072.500 por BAJA+2, −27.500 por envío)

| Mes | BAJA+2 | 73 + R1 a 3.900 | Máx. grilla 0,1 % (% clientes / envíos) | AUC | Entrenamiento (10 semillas) |
|---|---|---|---|---|---|
| 202001 | 521 | 263,5 | 264,7 (2,5 % / 3.573) | 0,9400 | 380 s |
| 202002 | 213 | 28,1 | 60,3 (1,1 % / 1.608) | 0,9504 | 396 s |
| 202003 | 398 | 161,2 | 165,8 (2,3 % / 3.411) | 0,9432 | 415 s |
| 202004 | 524 | 182,1 | 183,3 (3,8 % / 5.656) | 0,9319 | 370 s |
| **Total** | | **634,7** | **674,0** | | |

Contra lo que ya teníamos (sección 6 de `COMPARACION_PIPELINE_JAQUI.md`), a 3.900 envíos:

| Mes | 73 sin R1 (ensayo) | 73 + R1 | Jaqui S1 | 73 + R1 − Jaqui |
|---|---|---|---|---|
| 202001 | 261,3 | 263,5 | 270,4 | −7,0 |
| 202002 | 28,1 | 28,1 | 36,1 | −8,1 |
| 202003 | 162,3 | 161,2 | 167,5 | −6,4 |
| 202004 | 184,3 | 182,1 | 182,9 | −0,9 |
| **Total** | 635,8 | **634,7** | 657,0 | **−22,3 (−5,6 por mes)** |

**Lectura:** R1 no cambia nada en estos meses (−1,1 M en total, ruido). Jaqui sigue arriba en los 4 meses.
En el máximo de la curva también: 674,0 contra 703,7. La ventaja de Jaqui **no** era la reparación de las
rotas. Quedan como sospechosas la ventana de 10 meses y el tamaño del modelo (tareas 3a/3b, 2 × 2).

Ojo: "73 sin R1 (ensayo)" son las listas del ensayo, entrenadas con su propia corrida. No son las mismas
semillas ni el mismo proceso que el 73 + R1 de acá, así que la columna del medio no es un pareo exacto.

## Tarea 2: tiempo de la ventana de 10 meses (202004, 1 semilla, misma PC: 12 núcleos, 15,2 GB)

| Ventana | Train | Filas | Armado de datos | Entrenamiento 1 semilla | RAM máxima |
|---|---|---|---|---|---|
| 4 meses | 201911–202002 | 566.191 | 11 s | 39 s | 5,2 GB |
| 10 meses | 201905–202002 | 1.352.004 | 25 s | 74 s | 7,4 GB |

Con 10 meses, el entrenamiento tarda ×1,9 por semilla (con 2,4 veces más filas: el undersampling deja pasar
solo el 7 % de los CONTINUA) y la RAM sube 2,2 GB. **Estimación con el modelo 73 y 10 semillas: ~13 min por
mes** (hoy ~7). Entra en la PC. Con un modelo más grande (los hiperparámetros de Jaqui) va a ser bastante más:
se mide en 3a/3b.

## Tarea 3a: 73 + R1 con los hiperparámetros de Jaqui (intento 54), ventana 4 meses (05/12)

Misma receta (602 variables, R1, peso 2, r = 0,1, semillas 100–109). Solo cambian los hiperparámetros:
252 hojas, lr 0,0146, min_data_in_leaf 42, feature_fraction 0,649, bagging 0,864, 1.054 árboles. Regla del 2 × 2
fijada antes: gana con media ≥ +2,7 M por mes a 3.900 y ≥ 3 de 4 meses contra el 73 + R1 de 4 meses.

| Mes | 73 + R1 a 3.900 | HP Jaqui v4 a 3.900 | Δ | Máx. curva 73 / Jaqui-HP | AUC 73 / Jaqui-HP | Entrenamiento |
|---|---|---|---|---|---|---|
| 202001 | 263,5 | 264,6 | +1,1 | 264,7 / 266,9 | 0,9400 / 0,9371 | 1.323 s |
| 202002 | 28,1 | 34,7 | +6,6 | 60,3 / 61,1 | 0,9504 / 0,9495 | 1.234 s |
| 202003 | 161,2 | 159,0 | −2,2 | 165,8 / 165,1 | 0,9432 / 0,9441 | 1.217 s |
| 202004 | 182,1 | 181,0 | −1,1 | 183,3 / 188,5 | 0,9319 / 0,9300 | 1.224 s |
| **Media** | | | **+1,1** | | | ~21 min (×3,2) |

**No gana** (media +1,1 M, gana 2 de 4). Con 4 meses, el modelo grande de Jaqui no le saca ventaja a la receta
del 73: la diferencia con Jaqui (−5,6 M por mes) no se explica por el tamaño del modelo solo.

3b (10 meses) falló la primera vez: para 202001 la ventana 201902–201911 pide lags de 201812, que no existe. Se
arregló en `correr_r1.predecir` (los meses inexistentes quedan fuera: lag vacío, como en `tanda_seis`; con
ventana de 4 meses no cambia nada) y se volvió a lanzar el 05/12.

## Tarea 3b y tabla 2 × 2: hiperparámetros de Jaqui con 10 meses (05/12)

Misma receta y mismos hiperparámetros que 3a, con ventana de 10 meses (m−11..m−2). Contra el 73 + R1 con 4 meses
(regla del 2 × 2: gana con media ≥ +2,7 M por mes y ≥ 3 de 4).

| Mes | 73 + R1 (v4) | HP Jaqui v4 | **HP Jaqui v10** | Modelo 4m v4 (complemento) | Jaqui S1 (su pipeline) |
|---|---|---|---|---|---|
| 202001 | 263,5 | 264,6 | 260,2 | 264,6 | 270,4 |
| 202002 | 28,1 | 34,7 | 38,0 | 34,7 | 36,1 |
| 202003 | 161,2 | 159,0 | 164,5 | 164,5 | 167,5 |
| 202004 | 182,1 | 181,0 | 195,3 | 187,6 | 182,9 |
| **Total** | 634,7 | 639,2 | **657,8** | 651,2 | 657,0 |
| Δ por mes contra 73 + R1 | — | +1,1 (2 de 4) | **+5,8 (3 de 4)** | +4,1 (4 de 4) | +5,6 |
| AUC medio | 0,9414 | 0,9402 | 0,9433 | 0,9418 | |
| Entrenamiento por mes (10 semillas) | 6,6 min | 21 min | **32 min** | 4,3 min | |

- **HP Jaqui v10: GANA. HP Jaqui v4: no gana → la combinación "modelo grande + 10 meses" queda CONFIRMADA**
  con la regla fijada. Con eso, nuestra receta iguala a Jaqui (657,8 contra 657,0): su ventaja sobre el
  73 + R1 se explica por modelo grande + ventana larga, no por sus variables, el percentil ni la reparación.
- **Pero contra el modelo 4m (el principal nuevo)** la ventaja se achica: HP Jaqui v10 − modelo 4m =
  −4,4 / +3,3 / 0,0 / +7,7 → **+1,7 M por mes, gana 2 de 4**. No pasaría la regla.
- **Tiempo:** 32 min por mes solo el principal. Con la sombra, ~36 min: **no entra en el límite de 15 min**
  con 10 semillas (haría falta bajar a ~4 semillas, con más ruido).
- La búsqueda propia con ventana larga (tarea 6, `auto_research/optuna_largo/decisiones.md`) no encontró un
  modelo así y quedó descartada en 2019.
- Recordatorio: 2020 es exploratorio. Que el modelo 4m le saque +4,1 M por mes al 73 en 2020 tampoco decide
  nada (en 2019 empataron).
