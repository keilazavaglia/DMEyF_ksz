# Prueba 2: recencia y máximos — plan y regla (fijados ANTES de correr)

Fecha: 05/12/2026. Pedido de KSZ: "hacé la 2" de la lista acordada (la 1 y el resto, cocientes y validación
adversarial, quedan pendientes). Oficial (2019, juez de siempre). Una sola hipótesis contra el modelo 4m.

## Hipótesis

Un cliente que se va **deja de usar** el banco de a poco: primero abandona un canal (la tarjeta, el home
banking, la acreditación del sueldo) y después cierra. El modelo 4m ve hoy el valor del mes, el de 1 y 2 meses
atrás y sus cambios relativos, pero **no ve hacia atrás más de 2 meses** ni sabe si un valor bajo es "bajo para
este cliente". Dos tipos de columnas nuevas le dan eso:

1. **Meses seguidos en cero** (= meses desde el último uso), para 10 cantidades de operaciones: tarjeta Visa,
   Master y débito, sueldo (`cpayroll_trx`), home banking, app, transferencias emitidas y recibidas, cajero,
   débitos automáticos. Ejemplo: sin compras con Visa en junio, julio y agosto → `ctarjeta_visa_transacciones_mesescero`
   = 3 en agosto. Con lag 1 y 2 el modelo distingue 0, 1, 2 y "más de 2"; con esto distingue 3, 4, 5 y 6.
2. **Valor actual ÷ máximo de los últimos 6 meses**, para 10 montos y la actividad total (`ctrx_quarter`):
   saldo de caja de ahorro, saldo total, cuenta corriente, consumos Visa y Master, pagos Visa, sueldo,
   transferencias recibidas y emitidas. Ejemplo: sueldo de 200.000 hace 4 meses y 40.000 hoy → 0,2.
   Es una normalización **por cliente**: no depende de si el cliente es grande o chico, ni (casi) de la inflación.

Total: 20 columnas nuevas (602 → 622). Se calculan **después de R1** (sobre los datos reparados) y no se les
sacan lags ni deltas.

## Mecanismo esperado (qué tendría que verse si funciona)

- Más BAJA+2 en la parte alta de la lista: clientes que "se apagan" lento, que hoy tienen valores parecidos a
  los de un cliente chico estable. → sube recall/precisión a 3.900 y la ganancia.
- Algunas de las nuevas entre las ~50 más importantes (se guarda la importancia gain de la semilla 100).
- Si las nuevas casi no se usan (importancia muy baja), el resultado es empate por construcción: el modelo
  ya lo aproximaba con lag 1–2 y deltas.

## Referencia y control

**Modelo 4m** (MODELO_VIGENTE.md), predicciones guardadas en `C:/Users/keila/datos/optuna_4meses/modelo_4m`,
10 semillas 100–109 pareadas. Control: el de `rechequeo_4m` (la referencia corrida con el mismo código
reproduce la guardada; diferencia 0 el 05/12). El código de las 602 variables es el mismo; solo se agregan
columnas.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05), agosto y septiembre (train 201903–06). Δ = ganancia meseta nueva − modelo 4m
(`optuna_4meses/correr.informe`, igual que los re-chequeos):
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.
- **DUDOSO** (se analiza con KSZ antes de decidir): no queda mantenido pero en los 3 meses el Δ AUC supera
  2 desvíos entre semillas del Δ AUC pareado.

La decisión usa la **meseta**, como todas las pruebas anteriores. El corte fijo de 3.900 va en el reporte
(Δ a 3.900 por mes) pero no decide: cambiar la métrica de decisión ahora haría esta prueba incomparable con las
30 anteriores.

**Reporte** (no decide): por mes y en promedio, Δ meseta, Δ a 3.900, Δ ganancia máxima, % de la máxima a 3.900,
peor mes, AUC de cada lado y Δ AUC pareado (media y desvío), recall y precisión a 3.900, BAJA+2 del mes, e
importancia de las 20 nuevas.

## Alternativas consideradas

| Alternativa | Por qué no ahora |
|---|---|
| Ventana de 12 meses (recencia larga) | 2019 empieza en 201901: en julio el train tendría 1–4 meses de historia. Con 6 ya queda corta (ver limitaciones). |
| Las 20 columnas para todas las variables (~300 columnas) | Más ruido y más tiempo; con features nuevas la experiencia del proyecto es que pocas variables bien elegidas rinden igual o mejor (it. 49 sacó deltas y ganó). Si gana esta, se puede probar ampliar. |
| Probar recencia y máximos por separado | Es una sola idea ("cuánto se apagó respecto de su propia historia"); separarlas son 2 pruebas más contra el mismo juez (más riesgo de ganar por suerte). Si gana, se puede ver cuál aporta con la importancia. |
| Máximo de 6 meses ÷ en vez de mediana de 6 meses | El máximo marca mejor "cayó respecto de su mejor momento"; la mediana es más robusta a un mes raro. Queda como variante si esta sale DUDOSO. |

## Limitaciones

- **Historia corta en 2019 (la más importante).** Los datos empiezan en 201901. En julio, el mes de train
  201902 tiene 2 meses de historia y 201905 tiene 5; recién el mes que se predice (201907) tiene los 6. En
  agosto/septiembre pasa algo parecido (201903 tiene 3). El modelo aprende con columnas "más cortas" que las que
  ve al predecir (ej.: `mesescero` nunca pasa de 2 en 201902). Esto juega **en contra** de la prueba: si empata,
  no se puede descartar que en producción (2020, con historia completa) sirva. Si gana, gana a pesar de esto.
- `ratiomax6` está levemente sesgado por la inflación (en 6 meses de 2019, ~25 % nominal): un cliente estable
  tiende a quedar cerca de 1 en el mes actual. Es parejo para todos los clientes del mes, así que el orden se
  conserva.
- `mesescero` y lag 1–2 se superponen en 0, 1 y 2: lo nuevo está en 3 a 6.
- En el pipeline habría que leer 6 meses hacia atrás en vez de 3: más tiempo de lectura (a medir si gana;
  hoy 8,3 min el mes, límite 15).
- Va más de 30 pruebas contra el mismo juez: un "mantenido" chico (cerca de +1,9 M) se confirma en otro mes
  antes de adoptarlo (punto 3 de HISTORIAL §2.b).

## Autocrítica

- La elección de las 20 variables es mía (canales de uso y montos principales, la mayoría ya entre las más
  importantes del modelo). Otra elección podría dar otro resultado; no se va a "buscar" la lista con el juez.
- La "tendencia" (04/12, 27 columnas, incluía "meses en baja" de 4 meses) empató/perdió (−1,7 M con el 4m).
  Esta prueba se parece: lo distinto es mirar 6 meses y contar ceros (abandono), no pendientes. La expectativa
  honesta es **empate**; la prueba vale porque es la idea de variables que falta.

## Tiempo estimado

Control ~1 min (ya está entrenado), 2 entrenamientos de 10 semillas con 622 variables ~5–6 min cada uno (como
lag3/tendencia), juez ~2 min. **Total ~15–20 min.** Una sola corrida, sin nada en paralelo.
