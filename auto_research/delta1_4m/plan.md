# Modelo 4m + delta 1 del resto: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Pedido de KSZ ("Hacelo", 07/12): tener el número para la defensa de una variante que no estaba
medida sola. Oficial (2019, juez de siempre).

## Qué se sabe

- Modelo 4m (vigente) = lags 1 y 2 de todas las variables + deltas 1 y 2 **relativos** de los 73 montos, R1,
  602 variables, hiperparámetros de `optuna_4meses/hiperparametros.json`.
- 05/12, `rechequeo_4m` "deltas_todas" (+ deltas absolutos 1 **y** 2 del resto): **empate, −1,57 M**
  (+0,1 / −3,8 / −1,0), Δ AUC +0,0002.

## Variante (una sola modificación contra el modelo 4m)

**delta1_resto**: + delta 1 absoluto (valor actual − mes anterior) de las variables que **no** son montos
(conteos, banderas, fechas). Los montos siguen con sus deltas relativos 1 y 2, igual que en el 4m.
Es el punto intermedio entre el 4m y "deltas_todas".

**Hipótesis:** el delta 1 del resto lleva casi toda la información útil de "deltas_todas" con la mitad de
columnas nuevas, y puede ganar donde esa empató por diluir el muestreo de columnas (feature_fraction 0,49).
**Lo esperable (autocrítica):** empate. El delta 1 es exactamente actual − lag 1, y el modelo ya tiene las dos
columnas; los árboles pueden aproximar la resta con dos cortes.

## Juez y regla (la vigente, sin cambios; misma que rechequeo_4m)

Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado (`C:/Users/keila/datos/optuna_4meses/modelo_4m`).
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
Métricas que no deciden: Δ a 3.900, AUC por mes, Δ AUC pareado (DUDOSO si en los 3 meses supera 2 × su desvío).

**Control:** el modelo 4m corrido con este script, semilla 100, reproduce el guardado (diferencia ≤ 1e-9).

## Limitaciones

- Un solo juez ya usado muchas veces (julio–septiembre 2019): un "mantenido" justo por encima de 1,9 M pediría
  confirmación en otro mes.
- No se mira octubre ni 2020 para decidir.
- El pipeline no se toca con esta prueba; si saliera mantenida, pasarla al pipeline es otra decisión.

## Alternativas consideradas

- Delta 1 **relativo** también para el resto: no aplica bien a banderas y conteos con ceros (división por 0).
- Delta 1 solo de las 20 variables más importantes: menos columnas, pero elegir por importancia con el mismo juez
  introduce sesgo de selección.

## Agregado después del resultado (07/12, pedido de KSZ)

Δ a corte fijo 4.100 (el vigente del pipeline) con las mismas predicciones, sin reentrenar (`corte4100.py`,
`resultado_corte4100.json`): julio +4,4 M, agosto −1,1 M, septiembre +2,2 M, **media +1,83 M**. Pierde agosto y
queda debajo de 1,9 M: aun juzgada a 4.100 no se adoptaría. Control: a 3.900 da lo mismo que `resultado.json`.

## Tiempo estimado

Control ~5 min + variante ~10 min (dos ventanas de ~5 min). Total ~15 min. Corre Claude, en serie, con la PC
libre (sin corrida del pipeline en curso).
