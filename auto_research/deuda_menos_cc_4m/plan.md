# Modelo 4m + deuda menos cuenta corriente: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Idea de KSZ ("¿deuda menos cuenta corriente? Y lags"), después de tres empates con la deuda
(total +0,93 M, proporción −0,12 M, por transacción +0,01 M). Oficial (2019, juez de siempre).

## Variante

- **`deuda_menos_cc` = `Visa_msaldototal` + `Master_msaldototal` − `mcuenta_corriente`** (cuenta corriente con su
  signo; tarjetas: vacío o negativo = 0).
  - Si la cuenta corriente está **en rojo**, restar un negativo **suma** ese rojo a lo que debe en las tarjetas.
  - Si está **en positivo**, esa plata se **descuenta** de lo que debe en las tarjetas.
  - Alto = debe mucho y no tiene en la cuenta con qué pagarlo; negativo = tiene más en la cuenta que lo que debe.
- Más su lag 1 y 2 y sus deltas relativos 1 y 2 (es un monto, como los del 4m). 5 columnas, después de R1.

Se usa la deuda de tarjetas sola (sin el rojo) porque si la deuda ya incluyera el rojo de la cuenta corriente,
restar la cuenta corriente lo contaría dos veces.

## ¿Equivale a algo que el modelo ya tiene? (control en 201906, train, antes de correr)

Correlación de Spearman con las variables que el 4m ya tiene: **0,90 con `Visa_msaldototal`**, 0,51 con
`Master_msaldototal`, −0,31 con `mcuenta_corriente`, 0,00 con `mcuentas_saldo`. O sea, **en la mayoría de los
clientes es casi el saldo de la Visa**, que ya está en el modelo. Mediana: 3.913 en BAJA+2 contra 12.507 en CONTINUA
(los que se quedan usan más la tarjeta). Solo cambia en los clientes con la cuenta corriente grande, en rojo o en
positivo.

**Hipótesis (KSZ):** juntar lo que debe en tarjetas con lo que tiene o debe en la cuenta corriente mide si "le
alcanza" para pagar. **Lo esperable (autocrítica):** empate. Es casi el saldo de la Visa (que, como vimos, en los
CONTINUA es uso normal de la tarjeta y no deuda), y las otras tres versiones de deuda empataron.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado. Corte fijo 3.900 en el informe.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
Control: el 4m con este script, semilla 100, reproduce el guardado.

## Limitaciones

- Cuarta prueba sobre la misma idea (deuda), sacada de mirar los meses del juez: si alguna ganara justo, sería en
  parte por haber probado varias veces. Un "mantenido" pediría confirmación en otro mes.
- Los saldos de tarjeta mezclan pesos y dólares y no distinguen "deuda" de "consumo del mes que se paga entero".
- No se mira octubre ni 2020. El pipeline no se toca.

## Alternativas consideradas

- **Deuda total − cuenta corriente** (con el rojo dentro de la deuda): cuenta el rojo dos veces.
- **Rojo ÷ deuda total** (qué parte de la deuda es descubierto): propuesta antes; separa al que debe en la cuenta del
  que debe en la tarjeta. No es lo que pidió KSZ; queda para después si esta da señal.

## Tiempo estimado

Control \~5 min + variante \~10 min. Total \~15 min. Corre Claude, en serie, con la PC libre.

## Cancelada (07/12)

KSZ la canceló ("entonces no") al ver que repite información que el modelo ya tiene (casi el saldo de la Visa;
correlación 0,90). Se frenó a los pocos segundos de arrancar, durante el control; no hay resultado.
