# Tanda de seis pruebas contra el vigente (plan fijado el 04/12/2026, ANTES de correr)

Pedido de KSZ (en modo auto-research, "manejate vos"): ensamble 73 + sombra, indicador de reparada, Ridge contra
R1, variables del 95 %, ponderar meses recientes y ensamble rodante. **Nada de esto toca el pipeline**: solo se
escribe en esta carpeta y en `C:/Users/keila/datos/tanda_seis`. Octubre (201910) no se predice. La decisión de
pasar algo al pipeline es de KSZ.

## Referencia: el vigente = 73 + R1
Desde el 03/12 el pipeline repara las rotas con el mes anterior (R1) en los dos modelos. Por eso todas las
pruebas se comparan contra el **73 + R1**, no contra el 73 solo: cada una cambia **una sola cosa** respecto de lo
que hoy corre. Se entrena con 10 semillas (100–109), las mismas en todas las variantes (pareadas).
- **Control:** el vigente con las semillas 100–104 tiene que reproducir el 73 + R1 guardado de `rotas_r1/`
  (5 semillas) con diferencia ≤ 1e-6. Si no, se frena todo.
- En 2019 el detector marca 201904 (2 variables: débitos automáticos Visa) y 201905 (7: rentabilidad y comisiones).

## Juez (la regla de 3 meses, igual para las seis)
Julio (train 201902–05), agosto y septiembre (train 201903–06, un solo modelo). Contra el vigente:
- **mantenido:** gana en los tres meses (ganancia meseta), media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- También se anotan corte fijo 3.900, AUC y tiempo; no deciden.

## Las seis pruebas

| # | Prueba | Qué cambia (lo único) | Mecanismo / hipótesis | Qué espero |
|---|---|---|---|---|
| 1 | Ensamble vigente + sombra | Predicción = 50 % rango del vigente + 50 % rango de la sombra (baseline it. 0 + R1 + montos ÷ mediana del mes, 10 semillas) | Un ensamble suma cuando los modelos se equivocan distinto. La sombra tiene otras variables (deltas absolutos, montos deflactados) y otra forma (24 hojas). Flor: +3,9 M con un ensamble así | Empate o mantenido chico |
| 2 | Indicador de reparada | R2: R1 + una columna 0/1 por variable reparada (más sus lags) | El árbol deja de ver que el dato era una copia; el indicador se lo devuelve | Empate (en 2020 R2 − R1 = −0,8 M) |
| 3 | Ridge contra R1 | Las rotas se predicen con un Ridge en vez de copiar el mes anterior | Ridge reconstruye un valor distinto por cliente con las demás variables del mes; R1 asume "no cambió". Grupo de missings: +5,2 M en un mes | Empate: en 2019 hay pocas rotas y caen en el train |
| 4 | Variables del 95 % | Solo las variables que suman el 95 % de la importancia (gain) del vigente **en su propia ventana de train** | Menos ruido y menos tiempo por mes. Flor: +2,4 M (327 variables); Ema: ningún recorte pasó | Empate con menos tiempo |
| 5 | Meses recientes pesan más | Peso de cada mes de train × 0,8^antigüedad (1; 0,8; 0,64; 0,51), sobre el peso 2 de BAJA+2 | Si el comportamiento cambia con el tiempo, lo reciente se parece más al mes a predecir | Empate (Caro +3,2 M, otros negativo) |
| 6 | Ensamble rodante | 50 % rango del vigente + 50 % rango del **modelo del mes anterior** (misma receta, ventana un mes más vieja: julio con 201901–04, ago–sep con 201902–05) | En el pipeline cuesta 0 minutos: el modelo del mes pasado ya está entrenado. Promedia dos ventanas, baja la varianza | Empate |

Detalles fijados:
- **Ridge (3):** para cada rota de m, y = la variable en m−1 (sano o ya reparado); X = las demás variables de m−1
  que no están rotas en m + la misma variable en m−2. Se aplica en m con X = las demás de m + la variable en m−1.
  Faltantes → mediana; variables estandarizadas; alfa = 1, sin buscar.
- **95 % (4):** importancia gain promedio de las 10 semillas del vigente, calculada con su propio train (no mira
  los meses juzgados). Mismos hiperparámetros: `feature_fraction` 0,463 se aplica sobre menos variables.
- **Pesos (1 y 6):** 50/50 fijo, sin elegir con julio–septiembre. Se informa además la sombra sola y el modelo
  del mes anterior solo, como descripción (no deciden).
- **Indicador (2):** el 73 arma lag 1 y 2 de las columnas originales, así que el indicador entra con sus lags.

## Alternativas consideradas y descartadas
- Elegir el peso del ensamble con 201906: haría falta entrenar las dos cosas en 201901–04, donde 201901 no tiene
  lags; con 50/50 no hay nada que sobreajustar.
- Recorte por importancia con varios umbrales (90/95/99 %): son tres pruebas con chances de ganar por azar; se
  fija el 95 % de los otros grupos.
- Ponderar con decaimiento 0,6 o lineal: mismo motivo; 0,8 es moderado (el mes más viejo pesa la mitad).
- Ridge sobre todas las variables (como el grupo de missings): tapa vacíos que son señal ("no tiene el producto").

## Limitaciones y autocrítica
- **Seis comparaciones** contra el mismo margen: alguna puede pasar por azar. Lo que pase se confirma una sola vez
  en octubre, si KSZ decide.
- **Pruebas 2 y 3 en 2019 miden poco:** las rotas de 2019 son 9 variables (~8 % del gain), solo en el train; el
  mes a predecir nunca viene roto. En 2019 el indicador vale 0 en todos los meses a predecir. Lo que más importa
  (un mes como 202006) no se puede medir con 2019 sin mirar 2020.
- **Ensamble rodante en julio:** el modelo previo entrena con 201901, que no tiene lags (no existe 201812).
- **Un solo valor por idea** (0,8; 95 %; alfa 1; 50/50): un empate no descarta otro valor.
- Las ideas vienen de otros grupos con un solo mes de test (ruido ±4,6 M); en sus auto-research lo que subió
  agosto casi no pasó a octubre. Expectativa honesta: empates; el ensamble con la sombra es el que más chance tiene.

## Costo
Siete entrenamientos de 10 semillas × 2 ventanas, de a uno (nada en paralelo): vigente, sombra, indicador, Ridge,
95 % y reciente ~12 min cada uno; sombra y 95 % algo menos. Total **~1 h 20 min a 1 h 30 min**.
