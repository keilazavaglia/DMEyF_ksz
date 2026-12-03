# Optuna chico desde el 73: forma del árbol y cantidad de árboles juntos (plan fijado el 03/12/2026, ANTES de correr)

Pedido de KSZ: max_depth solo empató hacia abajo, pero con los árboles fijos en 400. Con árboles menos hondos cada
árbol aprende menos, así que el número óptimo de árboles probablemente sube: hay que mover juntos
max_depth, num_leaves, min_data_in_leaf y la cantidad de árboles.

## Qué se busca (todo lo demás fijo como en el 73)
- max_depth: −1 (sin límite) o 6 a 16.
- num_leaves: 32 a 256 (escala log; el 73 usa 122).
- min_data_in_leaf: 40 a 1.000 (escala log; el 73 usa 138).
- Árboles: 400 a 1.200 de a 100. No se sortea: cada intento entrena 1.200 árboles una vez y se mide cortando
  en 400, 500, ..., 1.200 (gratis); el valor del intento es el mejor corte.
- Fijos: lr 0,0101, feature_fraction 0,463, bagging 0,732/0,0732, BAJA+2 = 2, 602 variables.
- 30 intentos, TPE con semilla fija, 1 semilla de LightGBM (100). **El intento 0 es el 73 tal cual**, así se sabe
  cuánto da el 73 con el mismo criterio.

## Contra qué se optimiza (la decisión importante)
- **Recomendado, "interno":** train 201903–04, valida 201906. Es como Optuna eligió los hiperparámetros del 73.
  Julio, agosto y septiembre quedan **limpios** para el juez.
- **Alternativa, "2019":** la media de julio, agosto y septiembre con 1 semilla. Problema: después se "confirma"
  en los mismos tres meses. Con 30 intentos, el mejor gana en parte por haberse ajustado a esos meses, y eso
  no lo saca reentrenar con 10 semillas (saca el ruido de semilla, no el de selección). La confirmación sería
  optimista; la única confirmación limpia quedaría octubre.

## Juez (la regla de 3 meses)
El mejor intento, con 10 semillas (100–109), contra el 73 con las mismas 10 semillas (ya guardado por la prueba de
bagging). Julio (train 201902–05), agosto y septiembre (train 201903–06). Octubre no se predice.
- **mantenido:** gana en los tres meses, media ≥ +1,9 M y top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M. **descartado:** lo demás.
- Si el mejor intento es el 73 (intento 0), no se confirma nada: resultado "el 73 ya es el mejor de lo buscado".
- Con el objetivo "2019", además del margen, se informa el sesgo: cuánto ganaba el mejor en la búsqueda contra
  cuánto gana con 10 semillas.

## Limitaciones
- 1 semilla por intento: la diferencia entre intentos tiene ruido de semilla del orden del millón o más; Optuna
  puede elegir un intento con suerte. El juez con 10 semillas lo corrige en parte.
- "Interno" usa 2 meses de train; el número de árboles óptimo con 4 meses podría ser algo mayor (igual que en el 73,
  que tomó 400 del interno sin escalar).
- 30 intentos para 4 dimensiones es poco: alcanza para ver si hay una zona mejor, no para el óptimo fino.
- min_data_in_leaf y num_leaves ya los buscó Optuna en la iteración 7 (con otras variables y sin peso de BAJA+2).
- Nada entra al pipeline sin decisión de KSZ.

## Costo
- Interno: ~1 min por intento → ~30–45 min de búsqueda. Confirmación: hasta ~35 min (10 semillas x 2 ventanas,
  hasta 1.200 árboles). Total ~1 a 1,5 h.
- 2019: ~3 min por intento → ~1,5 h de búsqueda + confirmación → ~2 a 2,5 h.
Todo de a uno.
