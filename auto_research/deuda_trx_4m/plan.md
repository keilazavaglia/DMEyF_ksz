# Modelo 4m + deuda por transacción ("deuda con trx"): plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Idea de KSZ ("¿y si hacés deuda con trx?"), después de la deuda total (+0,93 M) y la proporción
de deuda (−0,12 M), las dos empate. Oficial (2019, juez de siempre).

## Variante (fijada antes de mirar el borde)

- deuda = parte negativa de `mcuenta_corriente` + `Visa_msaldototal` + `Master_msaldototal` (tarjetas: vacío o
  negativo = 0), igual que en la proporción de deuda.
- **`deuda_trx` = deuda ÷ (`ctrx_quarter` + 1)**: mucha deuda y poco movimiento da un número alto; sin deuda da 0.
  El +1 evita dividir por 0 en los clientes sin transacciones.
- Más su lag 1 y 2 y sus deltas relativos 1 y 2 (es un monto, como los del 4m). 5 columnas, después de R1.

**Hipótesis (KSZ):** la baja verdadera está en rojo **y** casi sin movimiento; el dormido que se queda, sin
deuda; la baja perdida, activa. El cociente junta las dos condiciones en un solo corte.

## Mirada al borde antes de correr (`borde.py`; descriptivo, meses del juez)

Dentro de la lista de 4.100, bajas atrapadas (1.022) contra falsas alarmas (10.050), AUC de cada cosa sola:

| | AUC (3 meses) | Jul / Ago / Sep | Mediana TP | Mediana FP |
| --- | --- | --- | --- | --- |
| Puntaje del 4m | 0,766 | 0,765 / 0,744 / 0,792 | 0,8 | 0,5 |
| Deuda | 0,669 | 0,666 / 0,682 / 0,658 | 5.659 | 1.061 |
| ctrx_quarter | **0,531** | 0,514 / 0,531 / 0,549 | **13** | **12** |
| Proporción de deuda | 0,634 | | 1,0 | 1,0 |
| **deuda_trx** | **0,673** | 0,671 / 0,685 / 0,665 | 555 | 71 |

**Lectura:** en el borde, las transacciones **no** separan: las bajas atrapadas y las falsas alarmas tienen el
mismo movimiento (13 contra 12 por trimestre), porque las dos están apagadas. Por eso `deuda_trx` separa casi lo
mismo que la deuda sola (0,673 contra 0,669). Las transacciones sí separan a las bajas perdidas (45 por trimestre),
pero esas están lejos del borde.

**Lo esperable (autocrítica):** empate, todavía más claro que con la deuda total: en el borde la parte "trx" no
aporta, y la parte "deuda" ya empató.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado. Corte fijo 3.900 en el informe.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
Control: el 4m con este script, semilla 100, reproduce el guardado.

## Limitaciones

- Tercera prueba sobre la misma idea (deuda), sacada de mirar los meses del juez: si alguna ganara justo, sería en
  parte por haber probado varias veces. Un "mantenido" pediría confirmación en otro mes.
- `ctrx_quarter` es de 3 meses y la deuda es del mes: mezcla escalas de tiempo.
- No se mira octubre ni 2020. El pipeline no se toca.

## Alternativas consideradas

- **Proporción de deuda × inactividad** (por ejemplo, prop_deuda ÷ (ctrx + 1)): acotada, pero la proporción ya
  empató y en el borde da 1,0 en los dos grupos.
- **Indicador "en rojo y con menos de 20 transacciones"**: más simple, pero el umbral se elegiría mirando estos datos.

## Tiempo estimado

Control \~5 min + variante \~10 min. Total \~15 min. Corre Claude, en serie, con la PC libre.
