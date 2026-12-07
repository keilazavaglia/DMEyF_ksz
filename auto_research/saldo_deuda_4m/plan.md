# Modelo 4m + proporción de deuda ("saldo sobre deuda"): plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Idea de KSZ ("¿y si hacés saldo sobre deuda?"), después del análisis de errores y de la
deuda total (empate, +0,93 M). Oficial (2019, juez de siempre).

## Por qué esta forma y no saldo ÷ deuda tal cual

La idea es separar a la falsa alarma típica (cliente dormido: poca plata y **sin deuda**) de la baja verdadera
(se apaga y **queda en rojo**). Pero la mayoría de las falsas alarmas tiene deuda 0, y saldo ÷ deuda daría
infinito justo en el grupo que queremos ver. Por eso se escribe como **proporción acotada**:

- plata = `mcaja_ahorro` + `mcaja_ahorro_dolares` + parte positiva de `mcuenta_corriente`
- deuda = parte negativa de `mcuenta_corriente` (descubierto usado) + `Visa_msaldototal` + `Master_msaldototal`
  (tarjetas: vacío o negativo = 0)
- **`prop_deuda` = deuda ÷ (plata + deuda)**: 0 = solo tiene plata, 1 = solo tiene deuda, 0,5 = mitad y mitad;
  vacío si no tiene ni plata ni deuda (LightGBM lo manda a su propia rama).

Dice lo mismo que saldo ÷ deuda (cuando una sube, la otra baja), pero sin infinitos y en la misma escala para un
cliente chico y uno grande (no depende de la inflación). A diferencia de la deuda total, usa la plata y la deuda
**brutas**, no el saldo neto (`mcuentas_saldo` compensa caja de ahorro con cuenta corriente).

**Control descriptivo en 201906 (train, antes de correr):** mediana 0,98 en BAJA+2, 0,996 en BAJA+1 y 0,33 en
CONTINUA; vacío en el 0,3 % de los clientes.

## Variante (una sola modificación contra el modelo 4m)

**saldo_deuda**: 5 columnas: `prop_deuda`, su lag 1 y 2, y sus deltas 1 y 2 **absolutos** (ya es una proporción;
el cambio de 0,2 a 0,9 se lee directo). Después de R1. 602 → 607 variables.

**Hipótesis:** dentro del borde de la lista, la proporción separa al dormido sin deuda (cerca de 0 o vacío) del que
se va en rojo (cerca de 1) en un solo corte, cosa que hoy el árbol arma con varios cortes sobre caja de ahorro,
cuenta corriente y tarjetas. **Lo esperable (autocrítica):** empate. La deuda total, que mide casi lo mismo, empató
(+0,93 M, pierde agosto); el modelo ya combina esas variables y el modelo chico del análisis de errores no le ganó
al 4m en el borde. Que separe tan bien sola (0,98 contra 0,33) no implica que sume: el modelo ya separa a esos
clientes con lo que tiene.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado. Corte fijo 3.900 en el informe.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
Métricas que no deciden: Δ a 3.900, AUC por mes, Δ AUC pareado. **Control:** el 4m con este script, semilla 100,
reproduce el guardado.

## Limitaciones

- Sale de mirar las bajas de julio a septiembre (meses del juez), y es la segunda prueba sobre la misma idea
  (deuda): si una de las dos ganara justo, sería en parte por haber probado dos veces. Un "mantenido" pediría
  confirmación en otro mes.
- `mcaja_ahorro_dolares` entra como viene (el banco no aclara si está en pesos); los saldos de tarjeta mezclan pesos
  y dólares. Plazos fijos e inversiones no entran en "plata" (los tiene menos del 12 % de los clientes).
- No se mira octubre ni 2020. El pipeline no se toca.

## Alternativas consideradas

- **Saldo ÷ (deuda + 1)**: es la idea literal, pero con deuda 0 da el saldo entero y con deuda chica explota; la
  escala depende de la inflación.
- **Saldo − deuda** (patrimonio neto): ya está casi en `mcuentas_saldo` y en la deuda total.
- **Sumar plazos fijos e inversiones a la plata**: más completo, pero mueve a pocos clientes y mezcla plata que no
  está disponible.

## Tiempo estimado

Control \~5 min + variante \~10 min. Total \~15 min. Corre Claude, en serie, con la PC libre.

## Resultado (07/12, agregado después de correr)

Control: el modelo 4m con este script, semilla 100, reproduce el guardado (diferencia 0).

| | Julio | Agosto | Septiembre | Media |
| --- | --- | --- | --- | --- |
| Δ meseta | −0,9 M | +0,1 M | +0,4 M | **−0,12 M** |
| Δ a 3.900 | 0,0 M | −2,2 M | +1,1 M | −0,37 M |
| Δ top-5000 BAJA+2 | +1 | 0 | −2 | −0,3 |
| AUC (ref) | 0,9135 (0,9132) | 0,9135 (0,9143) | 0,9122 (0,9123) | Δ −0,0002 |

**Veredicto: empate** (|media| < 1,9 M). Se mantiene el 4m. Aunque sola separa muy bien (mediana 0,98 en BAJA+2
contra 0,33 en CONTINUA), no le agrega nada al modelo: ya separa a esos clientes combinando caja de ahorro,
cuenta corriente y tarjetas.
