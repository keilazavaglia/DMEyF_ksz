# Optuna con 4 meses sobre el 73 + R1: resultado (04/12/2026)

Plan y regla: `plan.md` (commits `7727f7d`, `5eeeaff`, `22fdb8d`, todos antes de correr). Números completos:
`resultado.json`; búsqueda: `optuna_trials.csv` y `remedicion.csv` (CSV ignorados por git; el resumen va acá);
log: `log.txt`. Tiempo total: 42 min (búsqueda 21 min, re-medición 8 min, juez 11 min).

## Controles

- 73 + R1 corrido con este script, semilla 100: **diferencia 0** contra la semilla 100 guardada del vigente
  (tanda_seis), en los 3 meses. La comparación es pareada de verdad.
- objective binary verificado en cada entrenamiento (el undersampling por árbol está activo).

## Hiperparámetros: modelo 4m contra el 73

| | 73 (búsqueda con 2 meses, sobre el baseline) | **Modelo 4m** (4 meses, sobre 73 + R1) |
|---|---|---|
| num_leaves | 122 | **163** |
| min_data_in_leaf | 138 | **183** |
| learning_rate | 0,0101 | **0,0227** |
| árboles | 400 | **275** |
| learning_rate × árboles | 4,0 | **6,3** |
| feature_fraction | 0,46 | 0,49 |
| bagging_fraction (bajas por árbol) | 0,73 | 0,91 |

Los 5 finalistas re-medidos con 5 semillas en junio: 51 a 205 hojas, min_data 70 a 242, todos entre 252,5 y
256,9 M de meseta. Configuraciones muy distintas dan lo mismo: **es una meseta**. Ninguno se parece al modelo
de Jaqui (252 hojas, min_data 42, lr × árboles ≈ 15). Con 4 meses, Optuna no pide un modelo mucho más grande:
algo más de hojas y de aprendizaje total, pero con hojas igual de "prudentes" (min_data más alto).

## Juez (2019, 10 semillas pareadas, regla vigente)

| | Julio | Agosto | Septiembre | Media |
|---|---|---|---|---|
| Δ ganancia meseta | −0,40 M | +0,38 M | −1,64 M | **−0,55 M** |
| Δ a 3.900 envíos | −1,1 M | +2,2 M | −6,6 M | −1,83 M |
| Δ ganancia máxima de la curva | +1,57 M | +0,11 M | −4,07 M | −0,80 M |
| Δ BAJA+2 en los primeros 5.000 | 0 | +2 | −1 | +0,3 |
| AUC modelo 4m / 73 + R1 | 0,9132 / 0,9129 | 0,9143 / 0,9140 | 0,9123 / 0,9118 | Δ +0,0004 |
| Δ AUC pareado por semilla (media ± desvío) | −0,0005 ± 0,0015 | −0,0004 ± 0,0010 | −0,0004 ± 0,0008 | |
| % de la máxima a 3.900 (4m / 73) | 43,5 / 43,7 | 38,4 / 38,1 | 38,4 / 39,4 | |
| Recall a 3.900 (4m / 73) | 0,573 / 0,575 | 0,554 / 0,551 | 0,533 / 0,543 | |
| Precisión a 3.900 (4m / 73) | 0,096 / 0,097 | 0,077 / 0,077 | 0,084 / 0,086 | |

**Resultado según la regla: EMPATE** (|media| = 0,55 M < 1,9 M). No es DUDOSO: el AUC del promedio de semillas
sube apenas (+0,0003 a +0,0005), muy por debajo de 2 desvíos entre semillas (0,0016 a 0,0031). Además, semilla
por semilla el modelo 4m tiene un AUC algo **menor**: cada modelo suelto es un poco peor, y solo el promedio
empata.

## Decisión

- **El 73 se queda.** Los hiperparámetros buscados con 2 meses no estaban "mal" para 4 meses: buscar con
  4 meses da otro punto de la misma meseta, con el mismo rendimiento.
- **Las pruebas anteriores siguen valiendo**, en lo que dependía de los hiperparámetros.
- La sospecha "el 73 es chico para 4 meses" queda **refutada**. La de "un modelo grande necesita ventana
  larga" (Jaqui) sigue abierta: con 4 meses, Optuna no elige un modelo grande. Eso es coherente con que lo
  grande solo sirva con más datos, y lo miden 3a/3b (2020, exploratorio).
- Como salió empate (no descartado), los re-chequeos con el modelo 4m (`auto_research/rechequeo_4m`) corren
  igual, según el plan. Informan si las decisiones dependen del tamaño del modelo, pero el vigente sigue
  siendo el 73.
