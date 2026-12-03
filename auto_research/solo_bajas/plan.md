# Modelo solo con bajas (BAJA+2 contra BAJA+1) combinado con el 73 (plan fijado el 03/12/2026, ANTES de correr)

Idea de KSZ: un modelo entrenado solo con las bajas, sin undersampling, ajustado por su cuenta, que aprenda qué
separa "se va ya" (BAJA+1) de "se va en dos meses" (BAJA+2), y después combinarlo con el 73.

## Antecedentes (importantes)
- **Iteración 30 del auto-research:** exactamente esta estructura (P(baja) x P(BAJA+2 | baja), segundo modelo con
  las bajas de 201903–06, ~5.300 filas) con hiperparámetros fijados a mano (15 hojas, lr 0,05, 300 árboles,
  min_data 50) sobre el vigente 21: **−12,3 M en agosto, top5k −15, descartada.**
- **Otro grupo (Caro abierto):** "un modelo general más uno condicional entrenado sólo con bajas": **−9,05 M.**
- Lo que cambia ahora respecto de la 30: (1) el modelo de bajas se **ajusta** (Optuna) en vez de fijarse a mano;
  (2) la combinación tiene un **exponente a** elegido en junio, que puede suavizar el reordenamiento
  (a = 1 es el producto de la 30; a = 0 es el 73 solo); (3) la base es el 73 (con BAJA+2 peso 2).

## Mecanismo
El 73 estima P(baja) (BAJA+1 y BAJA+2 juntas). Arriba del ranking hay muchas BAJA+1, que no pagan. El modelo de bajas
estima P(BAJA+2 | baja): entre los que se van, quién se va más tarde. Puntaje = P(baja) x P(BAJA+2 | baja)^a.
- **A favor:** separa explícitamente lo que la ganancia necesita separar.
- **En contra:** BAJA+1 y BAJA+2 se parecen mucho (it 29, 30, 47); con ~1.300 bajas por mes el segundo modelo es
  ruidoso, y multiplicar por un número ruidoso desordena el tope (es lo que le pasó a la 30). Además, el segundo modelo
  se aplica a **todos** los clientes pero se entrenó solo con bajas: para un CONTINUA su P(BAJA+2 | baja) no tiene
  significado, y puede subirlo o bajarlo arbitrariamente.

## Etapa 1: ajustar el modelo de bajas (no mira julio–septiembre)
- Datos: las bajas de 201903–06 (las 602 variables del 73). Clase: BAJA+2 = 1, BAJA+1 = 0. Sin undersampling
  (bagging común entre 0,5 y 1).
- Validación: dejar un mes afuera (4 pliegues, 201903 a 201906), **AUC BAJA+2 contra BAJA+1**, media de los 4.
- Optuna 40 intentos (TPE, semilla fija), 1 semilla: num_leaves 4–64, lr 0,01–0,1, min_data_in_leaf 10–300,
  feature_fraction 0,1–0,8, bagging 0,5–1, lambda_l2 0,001–10; árboles 100–1.000 medidos de a 100 en cada intento.
  Intento 0 = la receta de la 30.
- **Competidor Random Forest** (pedido de KSZ, agregado antes de correr): misma validación (dejar un mes afuera,
  AUC BAJA+2 vs BAJA+1). Optuna 30 intentos (TPE, semilla fija): max_features 0,05–0,6, min_samples_leaf 2–100,
  max_samples 0,3–1, max_depth {sin límite, 6, 10, 15, 25}; 500 árboles fijos.
  - **Variables del RF (criterio fijado):** las **60 de mayor importancia (gain)** de un LightGBM de bajas con la
    receta de la it 30, entrenado **dentro de cada pliegue solo con los meses de entrenamiento de ese pliegue**
    (así el mes de validación no elige variables). En las etapas 1b y 2 se repite igual con los meses de train de
    cada ventana. No se usa la importancia del 73: mide baja contra CONTINUA, no BAJA+1 contra BAJA+2.
  - **Nulos en el RF:** quedan como nulos. El RF de scikit-learn (1.9, instalado) los maneja en cada corte mandándolos
    al lado que más gana, como LightGBM. No se imputa (imputar con la mediana borraría la señal de "no tiene el
    producto").
  - **Ganador (fijado):** el de mayor AUC medio; si el RF no supera al LightGBM por al menos 0,005, gana LightGBM
    (más simple y coherente con el 73). El ganador pasa a la etapa 1b.
- **Corte:** si el AUC medio del ganador es < 0,60, se frena: el modelo no separa lo suficiente para que valga combinarlo.

## Etapa 1b: elegir el exponente a (no mira julio–septiembre)
73 entrenado con 201903–04 (5 semillas) y modelo de bajas con las bajas de 201903–04, predicen 201906.
Ganancia meseta en 201906 para a = 0; 0,25; 0,5; 0,75; 1. Se elige el mejor. **Si el mejor es a = 0, se frena.**

## Etapa 2: juez (la regla de 3 meses)
Modelo de bajas con 10 semillas (100–109) en cada ventana (julio: bajas de 201902–05; agosto y septiembre: bajas de
201903–06), combinado con el 73 de 10 semillas guardado, con el a de la etapa 1b, contra el 73. Octubre no se predice.
- **mantenido:** gana en los tres meses, media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y top5k no cae más de 5. **descartado:** lo demás.
- Se informan también el AUC BAJA+2 vs BAJA+1 del modelo de bajas en julio–septiembre y el corte fijo 3.900.

## Limitaciones y autocrítica
- Antecedentes fuertes en contra (−12,3 M y −9 M). Mi expectativa: empate en el mejor caso, porque es probable que
  junio elija un a chico, y con a chico el 73 casi no cambia.
- Junio con 5 semillas de un 73 de 2 meses es un juez interno ruidoso para elegir a.
- 40 intentos sobre ~5.300 filas con validación por mes: el AUC elegido es optimista (selección).

## Alternativa anotada, sin correr: "estilo ganador"
En vez de P(BAJA+2 | baja), un segundo modelo BAJA+2 contra CONTINUA (sacando BAJA+1 del train) que reordena solo
el top del 73 (por ejemplo, los primeros 10.000). Antecedentes: entrenar solo con BAJA+2 como positiva dio +3,8 M al
otro grupo pero bajaba julio; acá la 18 (solo BAJA+2) dio +4,4 M y se descartó por AUC, la 25 (lo mismo sobre el
vigente 21) +0,8 M descartada, y la 47 (BAJA+1 como negativa) +0,9 M, empate. Sería la comparación natural si esta prueba no funciona.

## Costo
Etapa 1 ~10 min LightGBM + ~10 min RF (modelos chicos). Etapa 1b ~5 min. Etapa 2 ~10 min (el 73 de 10 semillas ya
está guardado; los modelos de bajas son chicos). Total **~35 min**, de a uno.
