# max_depth sobre el 73 (plan fijado el 03/12/2026, ANTES de correr)

Pedido de KSZ: probar si limitar la profundidad de los árboles mejora el 73. Hoy `max_depth = −1` (sin límite) y
Optuna nunca lo buscó (buscaba num_leaves, learning_rate, min_data_in_leaf, feature_fraction, bagging_fraction).

## Hipótesis y mecanismo
LightGBM crece **hoja por hoja**: en cada paso abre la hoja con más ganancia, esté donde esté. Con 122 hojas, un
árbol parejo tendría profundidad ~7 (2^7 = 128), pero el árbol real puede ser desparejo: una rama que se sigue
abriendo (una "cadena") llega mucho más hondo.
- **Hipótesis a favor:** las ramas muy hondas son reglas para grupos chicos de clientes, que cambian de un mes a
  otro; cortarlas obliga a gastar las 122 hojas en ramas más anchas y generales, y generaliza mejor.
- **Hipótesis en contra:** esas ramas hondas son interacciones reales de varias variables en grupos chicos de bajas;
  cortarlas pierde señal.
Con num_leaves fijo en 122, `max_depth = d` no reduce las hojas (si 2^d ≥ 122): cambia **la forma** del árbol.

## Paso 1: medir (sin variante, con control)
No hay un modelo del 73 guardado, así que hay que entrenarlo una vez: train 201903–06, 5 semillas, 400 árboles,
predice 201908. Sirve de **control**: tiene que reproducir `iteraciones/073/pred_201908.csv` (diferencia ≤ 1e-6);
si no, se frena. Se mide profundidad y hojas de los 2.000 árboles (`profundidades_73.csv`, `profundidades_resumen.json`).

## Qué se prueba según lo medido (fijado ahora)
- **A. Casi ningún árbol pasa de 10** (el 95 % tiene profundidad ≤ 10): probar `max_depth = 8`.
- **B. Muchos pasan de 12** (≥ 25 % de los árboles con profundidad > 12): probar `max_depth = 10` y después `14`.
- **C. Lo del medio:** probar `max_depth = 10`.
- Aviso: si el valor elegido recorta menos del 10 % de los árboles, el modelo casi no cambia y se espera empate.

## Juez (la regla de 3 meses, igual que R1)
Julio (train 201902–05), agosto y septiembre (train 201903–06), 5 semillas (100–104), pareado contra las
predicciones guardadas del 73. **Octubre (201910) no se predice.** Una sola diferencia con el 73: `max_depth`.
- **mantenido:** gana en los tres meses (ganancia meseta), media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- Se anotan también la ganancia con corte fijo 3.900, el AUC y las hojas reales por árbol (no deciden).
- En el caso B, si 10 y 14 salen los dos mantenidos, se elige el de mayor media (con sesgo de selección: por eso
  lo confirmaría octubre, que decide KSZ).

## Limitaciones
- Se cambia una sola cosa con el resto de los hiperparámetros fijos: Optuna los eligió sin límite de profundidad.
  Si max_depth pierde o empata, no prueba que sea inútil; quizás pediría otro num_leaves o learning_rate.
- Con dos variantes (caso B) hay dos oportunidades de ganar por azar; el margen de 1,9 M es por comparación.
- Tres meses de 2019, y julio con otra ventana de train. Nada entra al pipeline sin decisión de KSZ.

## Costo
Paso 1: ~4 min. Cada variante: ~8 min (julio + agosto–septiembre). Total ~12 min (A o C) o ~20 min (B). De a uno.
