# Modelo 4m + deuda total: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Pedido de KSZ ("ok probá"), después del análisis de errores. Oficial (2019, juez de siempre).

## Qué se vio antes (descriptivo, `errores_4m/`)

- Dentro de la lista de 4.100, lo que mejor separa a una baja verdadera (TP) de una falsa alarma (FP) es estar en
  rojo: cuenta corriente −3.845 contra −550 (mediana), saldo total −4.267 contra −644; AUC 0,66, igual en los 3 meses.
  La deuda de la Visa separa menos (0,55–0,56): la mayoría de las FP tiene la Visa en 0.
- En los 6 meses previos, las TP se endeudan: el saldo total va de −97 a −4.402 y la deuda Visa de 9.160 a 21.148.
- El modelo ve cada pedazo por separado (saldo, cuenta corriente, saldo Visa, saldo Master), no la suma.

## Variante (una sola modificación contra el modelo 4m)

**deuda_total**: 6 columnas nuevas.
- `deuda_total` = max(−`mcuentas_saldo`, 0) + `Visa_msaldototal` + `Master_msaldototal` (tarjetas: vacío o negativo
  cuentan 0). Es "todo lo que el cliente le debe al banco este mes" con lo que tenemos.
- `deuda_total_lag1`, `deuda_total_lag2` y `deuda_total_delta1`, `deuda_total_delta2` (relativos, como los montos).
- `deuda_sobre_sueldo` = `deuda_total` ÷ (`mpayroll` + `mpayroll2`); vacío si no cobra sueldo en el banco.
Después de R1. 602 → 608 variables.

**Hipótesis:** la deuda total separa mejor el borde de la lista que sus partes, porque una baja verdadera puede
estar en rojo en la cuenta o en la tarjeta, y el árbol necesita varios cortes para sumar las dos. **Mecanismo:** un
corte en `deuda_total` alto junta a los dos tipos de deudor en una sola rama.

**Lo esperable (autocrítica):** empate. (1) El modelo ya usa el saldo total y la cuenta corriente entre sus 10
variables más importantes y ya combina descubierto con cuenta corriente (lift 4,3 en el mapa). (2) El modelo chico
del análisis de errores, con todas las partes a mano, no le ganó al 4m en el borde. (3) Una parte de esas bajas
puede ser involuntaria (morosos), algo que la deuda no cambia.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado. Corte fijo 3.900 en el informe, como todas las pruebas.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
Métricas que no deciden: Δ a 3.900, AUC por mes, Δ AUC pareado (DUDOSO si en los 3 meses supera 2 × su desvío).
**Control:** el modelo 4m con este script, semilla 100, reproduce el guardado (diferencia ≤ 1e-9).

## Limitaciones

- **Sesgo de selección:** la idea sale de mirar las bajas de julio a septiembre (meses del juez). El patrón (TP en
  rojo, FP no) se vio igual en los 3 meses, pero no se confirmó en meses de train. Un "mantenido" justo arriba de
  1,9 M pediría confirmación en otro mes.
- `mcuentas_saldo` es el saldo neto de todas las cuentas: un cliente con 10.000 en la caja de ahorro y −10.000 en la
  cuenta corriente da 0 de rojo. No hay variable de "descubierto usado" por separado.
- Saldos de tarjeta en pesos y dólares mezclados en `msaldototal` (como los da el banco).
- No se mira octubre ni 2020. El pipeline no se toca.

## Alternativas consideradas

- **Solo la deuda de las tarjetas**: separa menos (0,55) que el rojo en la cuenta (0,66); la suma tiene más chances.
- **Deuda ÷ límite de compra** (qué tan cerca del tope está): mide otra cosa (uso de crédito) y no se vio en los errores.
- **Indicador "en rojo sí/no"**: más simple, pero pierde la magnitud, que es justo lo que separa (−3.845 contra −550).

## Tiempo estimado

Control \~5 min + variante \~10 min. Total \~15 min. Corre Claude, en serie, con la PC libre.

## Resultado (07/12, agregado después de correr)

Control: el modelo 4m con este script, semilla 100, reproduce el guardado (diferencia 0).

| | Julio | Agosto | Septiembre | Media |
| --- | --- | --- | --- | --- |
| Δ meseta | +1,6 M | −0,4 M | +1,6 M | **+0,93 M** |
| Δ a 3.900 | +5,5 M | −1,1 M | +4,4 M | +2,93 M |
| Δ top-5000 BAJA+2 | 0 | −3 | 0 | −1,0 |
| AUC (ref) | 0,9139 (0,9132) | 0,9136 (0,9143) | 0,9127 (0,9123) | Δ +0,0001 |

**Veredicto: empate** (|media| < 1,9 M; además pierde agosto). Se mantiene el 4m. Va hacia arriba en julio y
septiembre, pero dentro del ruido (~3 M por mes); a corte 3.900 también pierde agosto.
