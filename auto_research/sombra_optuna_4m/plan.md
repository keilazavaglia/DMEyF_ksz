# Optuna con 4 meses para la sombra: plan (fijado antes de correr, 09/12/2026)

Pedido de KSZ, "por las dudas". Carpeta aparte: **no toca el pipeline ni la sombra vigente y no va al
HISTORIAL** (pedido explícito). KSZ cree que no lo va a usar; el resultado es informativo.

## Por qué

La sombra (baseline it. 0 + R1 + montos ÷ mediana del mes, peso 1, US r = 0,1) entrena con 4 meses pero usa
los hiperparámetros del baseline (`hiperparametros_base.json`: 24 hojas, lr 0,014, min_data 45, ff 0,63,
bagging 0,77, 505 árboles), que nunca se buscaron con esa ventana ni con esa receta.

## Hipótesis y mecanismo

- **Hipótesis:** con 4 meses y 760 variables, Optuna elige un modelo más grande que 24 hojas (como pasó con el
  principal, que pasó de 122 a 163 hojas) y la sombra mejora un poco en el juez.
- **Mecanismo:** 24 hojas es un modelo chico; con el doble de datos que en la búsqueda original, hojas más
  finas pueden aprender patrones sin sobreajustar.
- **Qué la refuta:** que Optuna elija algo parecido a lo actual, o que en el juez empate o pierda.
  Antecedente: con el principal salió empate (−0,55 M), "otro punto de la misma meseta".

## Diseño (idéntico al modelo 4m, `optuna_4meses/plan.md`; solo cambia la receta)

- Control: la sombra actual corrida con este script, semilla 100, tiene que reproducir la guardada
  (`datos/tanda_seis/sombra`), diferencia ≤ 1e-9. Si no, se frena.
- Búsqueda: train 201901–04 → valida 201906; mismo espacio; 50 intentos; TPE semilla 12345; LightGBM semilla 17;
  hasta 3000 árboles con early stopping 100 por AUC de BAJA+2; objetivo = ganancia meseta en 201906.
- Re-medición: 5 mejores × 5 semillas (100–104) en junio; se elige el mejor promedio; árboles = su best_iteration.
- Juez: julio (train 201902–05), agosto y septiembre (201903–06), 10 semillas pareadas contra la sombra guardada.
  Regla de siempre (mantenido: gana los 3 meses y media ≥ +1,9 M; empate: |media| < 1,9 M), pero **solo
  informa**: no cambia la sombra sola. Octubre 2019 y 2020 no se miran.

## Alternativas

1. No buscar y dejarla como está: la sombra es un testigo, no se entrega. Es lo que KSZ espera usar.
2. Darle a la sombra los hiperparámetros del modelo 4m: no sirve, son de otra receta (602 variables, peso 2).
3. **Esta:** misma metodología que el principal, para que las dos estén buscadas igual.

## Limitaciones y autocrítica

- Igual que el 4m: 201901 sin lags (201812 no existe), y elegir con un solo mes (junio) es ruidoso aunque se
  re-mida con 5 semillas.
- Si sale "mejor", cambiar la sombra cambia también el testigo del reporte: hay que pensar si conviene un
  testigo mejor o uno estable. Por eso el resultado no decide solo.
