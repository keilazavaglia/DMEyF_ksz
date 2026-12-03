# Recorte previo del 10 % de CONTINUA: binary, ranking y Random Forest contra el 73 (plan fijado el 03/12/2026, ANTES de correr)

Pedidos de KSZ: (a) en vez de sortear CONTINUA en cada árbol (como el 73), recortar antes un 10 % de las CONTINUA y
quedarse con todas las bajas; (b) sobre esa muestra probar ranking; (c) y un Random Forest como modelo principal.

## La muestra: puchos disjuntos
En cada mes de train, las CONTINUA se reparten al azar (permutación fija por mes, semilla 2026) en **10 puchos
disjuntos del 10 %** (ningún cliente está en dos puchos). Cada corrida usa todas las bajas + un pucho:
- **Filtro: semillas 100–104 = puchos 0–4** (la mitad de las CONTINUA, cada semilla ve un pucho distinto).
- **Confirmación: semillas 105–109 = puchos 5–9**, que el filtro nunca vio. Así, si algo pasa el filtro, se confirma
  con otras CONTINUA y otras semillas.

## Variantes (las tres sobre la misma muestra en cada semilla)
- **R1 binary:** LightGBM con los hiperparámetros del 73 (122 hojas, lr 0,0101, min_data 138, ff 0,463, 400 árboles),
  BAJA+1 y BAJA+2 = 1, peso BAJA+2 = 2. Bagging común 0,732 por árbol: cada árbol ve el 73,2 % de las bajas y el
  7,32 % de las CONTINUA originales, **la misma proporción que el 73**. Lo único distinto del 73: las CONTINUA salen
  siempre del mismo pucho dentro de una semilla, en vez de sortearse de nuevo en cada árbol entre todas.
- **R2 ranking:** igual que R1 pero objective lambdarank. Relevancia CONTINUA 0, BAJA+1 1, BAJA+2 2 (ganancias del
  NDCG 0, 1, 3: BAJA+2 vale el triple que BAJA+1). Grupos = meses. lambdarank_truncation_level = 1.300 (≈ cuántas
  filas de la muestra caen en la zona de contacto de un mes). R2 contra R1 aísla "ranking contra binary".
- **R3 Random Forest:** 500 árboles, BAJA+2 con peso 2, sobre la misma muestra.
  - **Variables:** las **k** de mayor importancia (gain) de un LightGBM R1 (pucho 0) de la **misma ventana de train**.
    No mira los meses a predecir. **k ∈ {20, 40, 60, 100, 200} lo elige la validación interna** (pedido de KSZ:
    achicar el RF a las más relevantes, con la cantidad decidida por los datos y no a ojo).
  - **Hiperparámetros:** Optuna 20 intentos con validación interna: pucho 0 de 201903–04, valida **201906 completo**
    por ganancia meseta (k; max_features 0,05–0,5; min_samples_leaf 5–500; max_samples 0,3–1; max_depth sin límite,
    10 o 20). Se anota también el LightGBM R1 con el mismo criterio, como referencia.
  - **Nulos:** quedan como nulos; scikit-learn 1.9 los manda en cada corte al lado que más gana. No se imputa.

## Juez (julio, agosto, septiembre de 2019; octubre no se predice)
Julio con train 201902–05; agosto y septiembre con train 201903–06. Cada variante contra el 73 **con las mismas
semillas** (el 73 de 10 semillas ya está guardado, por semilla).
- **Filtro (5 semillas, puchos 0–4):** se descarta lo que pierde claro: media ≤ −1,9 M **o** pierde en los tres
  meses. Lo demás pasa a confirmar.
- **Confirmación (5 semillas nuevas, puchos 5–9):** la regla de siempre: **mantenido** si gana los tres meses, media
  ≥ +1,9 M y top5k medio no cae más de 5; **empate** si |media| < 1,9 M; si no, descartado. Se informa también el
  resultado con los 10 puchos juntos (no decide).
- R2 contra R1 se informa (no decide). Ranking: el puntaje no es probabilidad; las semillas se promedian por rango.

## Mecanismo e hipótesis
- **R1:** con el pucho fijo, todos los árboles de una semilla ven las mismas CONTINUA: menos diversidad entre árboles
  que en el 73 (que en 400 árboles termina viendo casi todas). Espero igual o algo peor; la ventaja es velocidad.
- **R2:** el ranking optimiza el orden de arriba, que es lo que paga, y la relevancia 0/1/2 pone a BAJA+1 entre
  CONTINUA y BAJA+2. En contra: antecedente **it 60** (lambdarank, grupos al azar de 2.000, sin undersampling,
  hiperparámetros del binary): **−4,3 M**, AUC −0,006, descartada; el otro grupo: −10,5 M. Y hoy BAJA+1 con menos
  peso perdió en julio.
- **R3:** el RF promedia árboles independientes y profundos; suele rendir menos que el boosting en ganancia de tope,
  y con 100 variables pierde parte de la señal. Lo espero claramente abajo; sirve como referencia de "otro algoritmo".

## Limitaciones
- Hiperparámetros del 73 en R1 y R2 (elegidos para binary con sorteo por árbol): un empate de R2 no descarta un
  ranking afinado (si R2 empata justo, se puede evaluar un Optuna chico de ranking).
- Grupos = meses (~16.000 filas cada uno) hacen el ranking caro: si **un** modelo de ranking tarda más de 10 min,
  se frena y se propone partir cada mes en grupos de 2.000 (como la it 60).
- 5 semillas en el filtro tienen más ruido que 10: por eso el filtro solo descarta lo que pierde claro.
- Tres variantes: tres chances de ganar por azar; por eso la confirmación es con puchos y semillas nuevos.

## Velocidad (pregunta de KSZ)
El recorte previo **no acelera mucho el entrenamiento binary**: cada árbol del 73 ya trabaja con ~47.000 filas y en
R1 también (misma proporción). Ahorra memoria y armado del dataset (64.000 filas en vez de 507.000). Para el ranking
sí es necesario: sin recorte serían listas de 130.000 clientes.

## Costo estimado (de a uno)
- RF hiperparámetros: ~10–15 min. R1: ~5 min. R3: ~10–15 min. R2: incierto (~3–8 min por modelo → 30–80 min;
  con el tope de 10 min por modelo). **Filtro total: ~1 a 2 h.** Confirmación: lo mismo por variante que pase.

## Opción A, atajos (agregado antes de correr, a pedido de KSZ de recortar)
- Optuna del RF con **10 intentos** (en vez de 20).
- **Frenado temprano:** cada variante corre primero agosto–septiembre; si pierde en los dos meses y la media de los
  dos es ≤ −1,9 M, se descarta sin correr julio.
- Orden: R1, R3, R2 (el ranking, el de costo incierto, al final). Si un modelo de ranking supera los 10 min, se frena
  R2 y se informa lo demás.
- Si KSZ elige B (sin RF) o C (solo R1): `--solo R1 R2` o `--solo R1`.
