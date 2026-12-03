# R1 (rotas → mes anterior) contra el 73 con la regla de 2019 (plan fijado el 03/12/2026, ANTES de correr)

Pedido de KSZ: validar R1 en 2019, sobre todo para controlar que **no empeore nada**. Antecedente
exploratorio: en 202006–09 R1 le ganó al 73 por +3,6 M de media y vacío perdió −4,1 M
(`exploratorio_2020/CONCLUSIONES.md`, entrada 2).

## Cambio
Una sola cosa respecto del 73: antes de armar lags y deltas, las variables que el detector de perfil marca
como rotas (calibrado solo con 2019: < 2 % de su nivel normal de los últimos 6 meses sanos, nivel ≥ 1.000
clientes) toman el valor del mismo cliente en el mes anterior; sin mes anterior, vacío; encadenado hasta 4
meses. En 2019 marca 201904 (2: débitos automáticos Visa) y 201905 (7: rentabilidad y comisiones). Entran
por el train y por los lags (201905 es el lag 2 de julio).

## Juez
Mismo esquema que el 73: julio (train 201902–05), agosto y septiembre (train 201903–06), 5 semillas
(100–104), pareado contra las predicciones guardadas del 73. Octubre no se predice. Control: "sin reparar"
en agosto debe reproducir `iteraciones/073/pred_201908.csv`; si no, se frena.

## Regla de 3 meses (la del proyecto)
- **mantenido:** gana en los tres meses (ganancia meseta), media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- Para el objetivo de KSZ ("que no empeore"): **R1 no empeora** si el resultado es empate o mantenido.
  También se anota la ganancia con corte fijo 3.900, que no decide.

## Limitaciones
En 2019 las roturas son menos (9 variables, la familia de rentabilidad ≈ 8 % del gain) y caen en el train, no en el mes a predecir: se espera
empate. Este juez controla que R1 no haga daño; no puede mostrar la ganancia de 202006.

Costo: 3 entrenamientos con 5 semillas (control, julio, agosto–septiembre), ~12 min, de a uno.
