# Exploratorio 2020: tendencia de 6 meses sobre el 73 + R1 (plan fijado el 04/12/2026, ANTES de correr)

Pedido de KSZ (04/12): después de que la tendencia de 4 meses quedara descartada en 2019 (−2,3 M,
`auto_research/tendencia/`), probar la ventana de 6 meses, que en 2019 no se podía medir (la historia empieza
en 201901). Es **exploratorio** ("medio trampa"): no decide nada sobre el pipeline; KSZ decide qué pasa.

## Hipótesis
Con 6 meses la tendencia deja de ser redundante con lag 1, lag 2 y los deltas: ve una caída larga y sostenida
que el 73 no ve. Si es así, la tendencia de 6 meses mejora la ganancia del 73 + R1.

## Qué cambia (una sola cosa, juzgada como grupo)
El 73 + R1 del exploratorio de inflación (mismos meses, receta y 10 semillas) + 27 columnas: las mismas 9
variables y 3 columnas de `auto_research/tendencia/`, con ventana m−5 … m (pendiente ÷ nivel, CV, meses
seguidos en baja de 0 a 5). Pendiente y CV vacías con menos de 4 de 6 meses con dato.
Pareo estricto: las 602 variables salen de la misma carga y reparación que la referencia; la tendencia sale
de una carga aparte de las 9 variables (R1 aplicado a esas 9).

## Regla (la del exploratorio de inflación, contra el 73 + R1 guardado; meses 202004–202009)
Métrica principal: ganancia con corte fijo 3.900.
- **Mejora:** media de los 6 meses ≥ +1,6 M, gana en al menos 4 de 6 y el AUC medio no baja.
- **Empate:** |media| < 1,6 M. **Pierde:** lo demás.
- Informativo (estándar, no decide): Δ meseta, % de la ganancia máxima, peor mes, AUC, precisión y recall
  en la lista de 3.900, BAJA+2 del mes, tiempo extra e importancia de las columnas nuevas.

## Limitaciones y autocrítica
- Si mejora, no separa "6 meses" de "estar en 2020": haría falta la versión de 4 meses en 2020 (otra hora).
  Se corre solo si esta mejora.
- 2020 tiene la cuarentena (abril–mayo) y 43 variables rotas en 202006: un mes raro puede mover mucho el
  promedio; por eso se exige ganar en 4 de 6.
- Es la segunda mirada a la misma idea: si gana por poco, no alcanza para el pipeline sin otra confirmación.

## Alternativas
Versión de 4 meses en 2020 (para separar ventana de año); tendencia de 6 meses sobre todas las variables (más
caro y ruidoso). Ninguna ahora.

## Cómo se corre
`.venv/Scripts/python.exe -u exploratorio_2020/tendencia6/correr.py` (desde `py`): 6 modelos, ~55–60 min.
