# Modelo 4m + ticket de débitos automáticos: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Pedido de KSZ ("probá ticket promedio a ver cómo da de débitos automáticos"). Oficial (2019,
juez de siempre). Sale del mapa de relaciones (`exploratorio_variables/relaciones.md`) y de la mirada a los
tickets de las bajas (`exploratorio_variables/tickets_bajas.py`, `debitos_bajas.py`).

## Qué se vio antes (descriptivo)

- Entre los clientes que usan débitos automáticos de la cuenta, cantidad y monto casi no se parecen (Spearman 0,56
  solo entre los que usan): el monto por débito es información que el modelo no tiene armada.
- Mediana del ticket (monto ÷ cantidad) de débitos de la cuenta en el mes en que son BAJA+2: **75 a 216 $** en los
  meses de train (201903–06) contra **\~1.000–1.100 $** de los CONTINUA. Se repite en agosto (111) y septiembre
  (431). Cinco meses antes, el de las bajas ya era más bajo (283–822) y cae hacia el mes de la baja.
- Los BAJA+2 con débito en la cuenta son pocos: **20–21 %** (\~110–170 clientes por mes), contra 49 % de los CONTINUA.

## Variante (una sola modificación contra el modelo 4m)

**ticket_debitos**: 5 columnas nuevas, tratadas como un monto más del 4m:
- `ticket_debitos` = `mcuenta_debitos_automaticos` ÷ `ccuenta_debitos_automaticos` del mes; vacío si la cantidad es 0.
- `ticket_debitos_lag1`, `ticket_debitos_lag2`: el mismo cociente 1 y 2 meses antes.
- `ticket_debitos_delta1`, `ticket_debitos_delta2`: delta **relativo** (actual − anterior) ÷ |anterior|, igual que
  los deltas de montos del 4m; vacío si el anterior es 0 o falta.
Se calcula después de R1 (con las variables rotas ya reparadas). 602 → 607 variables.

**Hipótesis:** el ticket separa a los que dan de baja débitos grandes (servicios, seguros) y se quedan con los
chicos, antes de irse. **Mecanismo:** un árbol corta una variable por vez; para aproximar un cociente necesita
muchos cortes combinando monto y cantidad, y con pocos clientes (\~20 % de las bajas) no los arma. Darle el cociente
hecho lo vuelve un solo corte.

**Lo esperable (autocrítica):** empate. (1) Afecta a pocas bajas: \~120 por mes; aun separando bien, el máximo
posible es chico. (2) El modelo ya tiene monto, cantidad, lags y deltas de las dos, y saber que "dejó de tener
débitos" (cantidad → 0) es la señal fuerte, que ya ve. (3) 5 columnas entre 607 con `feature_fraction` 0,49: el
árbol las ve en la mitad de los árboles.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado (`C:/Users/keila/datos/optuna_4meses/modelo_4m`). Corte fijo 3.900 en el informe, como todas las pruebas.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
Métricas que no deciden: Δ a 3.900, AUC por mes, Δ AUC pareado (DUDOSO si en los 3 meses supera 2 × su desvío).

**Control:** el modelo 4m corrido con este script, semilla 100, reproduce el guardado (diferencia ≤ 1e-9).

## Limitaciones

- **Sesgo de selección:** la idea salió de mirar las bajas de agosto y septiembre, que son meses del juez. Para
  achicarlo, el patrón se confirmó antes en las bajas de 201903–06 (train), donde es igual de claro. Aun así, un
  "mantenido" justo por encima de 1,9 M pediría confirmación en otro mes; julio pesa más que agosto y septiembre.
- Un solo juez usado muchas veces. No se mira octubre ni 2020 para decidir.
- El pipeline no se toca con esta prueba; si saliera mantenida, pasarla al pipeline es otra decisión de KSZ.

## Alternativas consideradas

- **Ticket de los tres débitos juntos** (cuenta + Visa + Master): más clientes, pero la Visa está rota en 201904 y
  201909 (débitos Visa en 0 para todos) y mezcla débitos de tarjeta con los de la cuenta. Queda para después si esta da señal.
- **Solo el ticket del mes (1 columna):** más simple, pero el patrón es una caída en el tiempo; sin lags ni deltas el
  modelo no la ve.
- **Familia completa de tickets** (sueldo, transferencias, Visa, Master, débitos): más chances de ganar, pero mezcla
  tickets donde no se vio nada (sueldo, Visa: el ticket de las bajas es parecido) y, si gana, no se sabe cuál aportó.

## Tiempo estimado

Control \~5 min + variante \~10 min. Total \~15 min. Corre Claude, en serie, con la PC libre.

## Resultado (07/12, agregado después de correr)

Control: el modelo 4m con este script, semilla 100, reproduce el guardado (diferencia 0).

| | Julio | Agosto | Septiembre | Media |
| --- | --- | --- | --- | --- |
| Δ meseta | −1,8 M | +1,3 M | +0,0 M | **−0,18 M** |
| Δ a 3.900 | −1,1 M | +1,1 M | +4,4 M | +1,47 M |
| Δ top-5000 BAJA+2 | −3 | −1 | +3 | −0,3 |
| AUC (ref) | 0,9131 (0,9132) | 0,9139 (0,9143) | 0,9121 (0,9123) | Δ −0,0003 |

**Veredicto: empate** (|media| < 1,9 M). Se mantiene el 4m. Lo esperado en la autocrítica: el ticket afecta a pocas
bajas (~120 por mes) y la señal fuerte, que dejó de tener débitos, el modelo ya la ve con la cantidad.
