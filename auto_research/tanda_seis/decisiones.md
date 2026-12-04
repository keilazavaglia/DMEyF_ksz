# Tanda de seis pruebas contra el vigente (73 + R1): resultado (04/12/2026)

Plan: `plan.md` (commit b5bdb8e, antes de correr). Números: `resultado.json`, `log.txt`.
Control: el vigente con semillas 100–104 reprodujo el 73 + R1 guardado (diferencia máxima 1e-16).
10 semillas (100–109), pareadas. Δ ganancia meseta en millones contra el vigente. Octubre no se miró.

| # | Prueba | Julio | Agosto | Sept | **Media** | Corte 3.900 | Top5k | Resultado |
|---|---|---|---|---|---|---|---|---|
| 1 | Ensamble vigente + sombra (50/50 rangos) | −6,86 | −7,08 | −4,80 | **−6,25** | −6,60 | −3,7 | descartado |
| | *(sombra + R1 sola, no decide)* | −17,80 | −17,76 | −6,82 | −14,12 | −15,40 | −8,7 | — |
| 2 | Indicador de reparada (R2) | −2,37 | −1,43 | −1,39 | **−1,73** | +0,73 | −2,0 | empate |
| 3 | Ridge en vez de R1 | −5,68 | +0,52 | −0,71 | **−1,96** | −2,20 | −1,3 | descartado (por 0,06 M) |
| 4 | Variables del 95 % (229–236 de 602) | −1,72 | −2,12 | −3,07 | **−2,30** | −1,47 | −2,7 | descartado |
| 5 | Meses recientes × 0,8 | −4,74 | −0,50 | −1,56 | **−2,27** | −2,57 | −4,0 | descartado |
| 6 | Ensamble rodante (vigente + modelo del mes anterior) | +2,03 | −1,54 | −0,02 | **+0,16** | +1,83 | +0,7 | empate |
| | *(modelo del mes anterior solo, no decide)* | +0,62 | −4,23 | −1,95 | −1,85 | 0,00 | −2,0 | — |

Tiempos de entrenamiento (10 semillas, las dos ventanas): vigente 873 s; sombra 554 s; 95 % 447 s (−49 %).

**Resultado: ninguna se mantiene.** El vigente (73 + R1) queda como está. Nada cambia en el pipeline.

## Lectura
- **Ensamble con la sombra: pierde claro.** En 2019 la sombra sola queda 14 M debajo del vigente (en julio y
  agosto, −18 M): no es "otro modelo igual de bueno que se equivoca distinto", es un modelo bastante peor, y
  mezclarlo 50/50 arrastra al vigente. En el ensayo 2020 la diferencia era chica (la principal ganaba 6 de 9
  meses por poco) porque en 2020 el 73 también cae; en 2019 la brecha es grande. Un peso menor a la sombra
  (por ejemplo 80/20) sería otra prueba, con poca chance: el ensamble no mejoró ni el AUC en dos de tres meses.
- **Ensamble rodante: el único positivo, pero empate** (+0,16 M; julio +2,0, agosto −1,5). No suma ni resta.
  Lo interesante: el modelo del mes anterior solo pierde apenas 1,9 M. Sirve como respaldo si un mes no llega
  a tiempo (ya está en el plan del pipeline: "predecir con el modelo del mes anterior").
- **Indicador de reparada: empate hacia abajo**, igual que en 2020 (R2 − R1 = −0,8 M). R1 solo alcanza.
- **Ridge: pierde por julio (−5,7 M)** y apenas pasa el límite de descarte. Copiar el mes anterior es igual o
  mejor y mucho más simple. Como se anticipó, 2019 mide poco acá (las rotas caen solo en el train).
- **Variables del 95 %: pierde los tres meses (−2,3 M)** pero entrena en la mitad de tiempo. Con 602 variables
  el 73 todavía saca algo de las de menor importancia. Si algún día el tiempo aprieta (límite de 15 min por mes;
  hoy se usa ~9), es la palanca más barata: cuesta ~2 M por mes.
- **Meses recientes con más peso: pierde (−2,3 M)**, sobre todo en julio. Los 4 meses aportan parecido; no
  conviene descontar los viejos.

## Autocrítica
- Seis comparaciones: ninguna pasó, así que no hay riesgo de un falso positivo que llevar a octubre.
- Ridge y 95 % quedan "descartado" por muy poco (−1,96 y −2,30 contra −1,9): en la práctica, empates hacia
  abajo. Ninguna lectura cambia: las dos pierden.
- Pruebas 2 y 3 no pueden mostrar el caso 202006 (mes a predecir roto); para eso queda el exploratorio de 2020.
- Con esta tanda son 12 pruebas seguidas sobre el 73 sin mejora (hiperparámetros, forma de entrenar, ensambles,
  imputación, selección de variables, pesos por mes): el 73 + R1 está en una meseta.

## Candidato guardado para el pipeline (pedido de KSZ, 04/12/2026)
KSZ pidió dejar el **ensamble rodante** anotado para decidir si entra al pipeline. Datos para esa decisión:
- Resultado: empate, +0,16 M de media (julio +2,0, agosto −1,5, septiembre 0,0); corte 3.900 +1,8 M; top5k +0,7;
  AUC igual o apenas mejor en los tres meses. Es la única de la tanda con media positiva.
- Costo en el pipeline: ~0 min (el modelo del mes anterior ya está entrenado; hay que guardarlo en disco cada mes
  y predecir el mes nuevo con él: unos segundos por semilla).
- Cómo sería: predicción final = 0,5 × rango del modelo de este mes + 0,5 × rango del modelo del mes anterior.
  El primer mes de la secuencia no tiene modelo anterior: va el modelo solo.
- A favor: no cuesta tiempo, promedia dos ventanas y amortigua un mes de train raro; deja guardado el respaldo
  que el pipeline ya prevé si un mes no llega a tiempo.
- En contra: por la regla es un empate (no suma en 2019); agrega una pieza más que puede fallar (leer el modelo
  viejo); con los meses de 2020 cambiando rápido, el modelo viejo puede pesar en contra.
- Sin confirmar en octubre. Nada se cambió en el pipeline: lo decide KSZ.
