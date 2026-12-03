# Cuatro parámetros de LightGBM sin mirar, contra el 73 (plan fijado el 03/12/2026, ANTES de correr)

Pedido de KSZ: probar los parámetros de LightGBM que nunca se buscaron. Cada uno **por separado**, con un valor
fijado de antemano (sin Optuna: hoy la búsqueda interna con 1 semilla no distinguió), todo lo demás igual al 73.

## Variantes y mecanismo
- **ps50: path_smooth = 50** (hoy 0). El valor de cada hoja se acerca al de su nodo padre:
  hoja = (n·propio + 50·padre) / (n + 50), con n = filas de la hoja. Una hoja de 138 filas (el mínimo) queda 73 % propia;
  una de 1.000, 95 %. Frena justo las hojas chicas al final de las ramas hondas que medimos hoy (profundidad mediana 22)
  sin cortarlas, a diferencia de max_depth. **La que más chance le doy.**
- **extra: extra_trees = true** (hoy false). En cada corte se sortea un umbral por variable en vez de buscar el mejor.
  Árboles más distintos entre sí y menos atados a umbrales exactos (que se corren con la inflación). En contra: suele
  pedir más árboles y acá quedan 400.
- **extra800: extra_trees = true con 800 árboles** (agregado antes de correr, pedido de KSZ): como extra_trees sortea
  los umbrales, cada árbol aprende menos y suele necesitar más árboles; con 400 se lo juzgaría en desventaja.
  extra contra extra800 muestra cuánto pesa la cantidad de árboles. Cinco variantes en total.
- **bynode: feature_fraction_bynode = 0,5** (hoy 1). El 73 sortea el 46 % de las variables por árbol; esto además sortea
  la mitad de esas en cada nodo (~23 % por corte). Con 602 variables muy redundantes (original, lags, deltas), puede
  repartir mejor el uso de variables.
- **bin63: max_bin = 63** (hoy 255). Menos umbrales posibles por variable: cortes más gruesos, más regularización.
  Espero poco: con 500.000 filas, 255 ya es fino y 63 puede perder detalle en montos.

## Control
Antes de las variantes (1 semilla, ventana agosto–septiembre): sin parámetros extra tiene que reproducir el 73 guardado
(diferencia ≤ 1e-6). Si no, se frena.

## Juez (la regla de 3 meses)
10 semillas (100–109) contra el 73 con las mismas semillas (guardado). Julio (train 201902–05), agosto y septiembre
(train 201903–06). **Octubre (201910) no se predice.** Cada variante contra el 73:
- **mantenido:** gana en los tres meses, media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- Si más de una queda mantenida: se elige la de mayor media, y combinarlas sería otra prueba (con su propio plan).

## Limitaciones y autocrítica
- Un solo valor por parámetro, elegido a ojo con el mecanismo: si empata, no descarta otro valor (por ejemplo
  path_smooth 10 o 200).
- 400 árboles y el resto se eligieron sin estos parámetros (extra_trees en particular suele querer más árboles).
- Cinco variantes: cinco chances de ganar por azar; el margen de 1,9 M es por comparación.
- Expectativa honesta: empates. El 73 parece estar en una meseta de hiperparámetros (max_depth, bagging, Optuna de
  forma). path_smooth es la excepción con un mecanismo que conecta con lo medido.

## Costo
Control ~2 min + 5 variantes x 10 semillas x 2 ventanas (~12 min cada una; extra800 ~20 min; extra_trees y
max_bin 63 algo más rápidos) ≈ **~1 h**, de a uno.
