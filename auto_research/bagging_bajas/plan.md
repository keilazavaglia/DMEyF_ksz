# Bagging de las bajas sobre el 73 (plan fijado el 03/12/2026, ANTES de correr)

Pedido de KSZ (cola de pruebas del 73). Dos variantes contra el 73, con 10 semillas.

## Qué hace hoy el 73
Undersampling familia 1, sorteo por árbol: cada árbol ve el 73,2 % de las bajas (pos_bagging_fraction = 0,732)
y el 7,32 % de las CONTINUA (neg = 0,732 x 0,1). Pesos: BAJA+2 = 2, BAJA+1 = 1, CONTINUA = 1.

## Variantes
- **A:** pos_bagging_fraction = 1 y neg_bagging_fraction = 0,10. Cada árbol ve **todas** las bajas y el 10 % de
  las CONTINUA. La proporción CONTINUA/bajas por árbol queda igual que en el 73 (0,10/1 = 0,0732/0,732); lo que
  cambia es que las bajas dejan de sortearse y cada árbol ve ~37 % más filas.
- **B:** A + peso 10 en CONTINUA (BAJA+2 = 2, BAJA+1 = 1). Con r = 0,1, pesar las CONTINUA por 1/r = 10 devuelve,
  en esperanza, el peso total que las CONTINUA tienen en los datos completos: el undersampling queda como un
  ahorro de cómputo y deja de cambiar el balance que ve el gradiente.

## Hipótesis y mecanismo
- **A, a favor:** las bajas son pocas; sortearlas tira información en cada árbol. **En contra:** el sorteo de bajas
  da diversidad entre árboles (decorrelación); con todas las bajas siempre, los árboles se parecen más y pueden
  sobreajustar a bajas puntuales.
- **B, a favor:** el modelo aprende con el balance real de clases, con menos sesgo hacia predecir baja. Pista del
  otro grupo (PDF "resumen experimentos"): submuestrear CONTINUA o subir mucho el peso de las positivas siempre les
  empeoró. **En contra:** el ranking es lo que importa para la ganancia, y el 73 ya está afinado (Optuna, 400 árboles,
  peso BAJA+2 = 2) con el balance del undersampling; cambiarlo sin re-afinar puede perder.

## Juez (la regla de 3 meses)
Julio (train 201902–05), agosto y septiembre (train 201903–06). **10 semillas (100–109)**, las mismas para el 73,
A y B: el 73 se reentrena con las 10. **Octubre (201910) no se predice.**
- **mantenido:** gana en los tres meses (ganancia meseta), media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- Deciden A contra 73 y B contra 73. B contra A se informa (aísla el efecto del peso 10) pero no decide.
- Si A y B salen las dos mantenidas, se elige la de mayor media (sesgo de selección: lo confirmaría octubre, que
  decide KSZ).
- Control sin costo extra: el promedio de las semillas 100–104 del 73 reentrenado tiene que reproducir las
  predicciones guardadas del 73 en los tres meses (diferencia ≤ 1e-6). Si no, se frena antes de juzgar.
- Se anotan también el corte fijo 3.900 y el AUC (no deciden; el AUC de B puede cambiar por el balance).

## Limitaciones
- El margen 1,9 M se calibró con 5 semillas; con 10 el ruido es menor, así que el margen queda conservador
  (puede dejar pasar como empate una mejora chica real).
- A cambia dos números (pos y neg) aunque mantiene la proporción; B contra el 73 son dos cambios (bagging y peso):
  por eso se informa B contra A.
- 400 árboles, learning_rate y min_data_in_leaf se eligieron con el bagging del 73; A y B no se re-afinan.
  min_data_in_leaf cuenta filas, no pesos: en B las hojas con muchas CONTINUA pesan más sin tener más filas.
- Peso de CONTINUA en el otro grupo: el PDF solo dice que Ema (abierto, it 8) dejó BAJA+1 con peso 0,3
  (+8,06 M en agosto); no dice el peso de CONTINUA (lo más probable, 1, porque solo cambiaron BAJA+1).

## Costo
Por ventana se arma el dataset una vez y se entrenan 73, A y B con 10 semillas cada uno (A y B ven ~37 % más
filas por árbol). Estimado: ~40–45 min en total, de a uno, nada en paralelo.
