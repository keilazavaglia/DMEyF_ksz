# Análisis de errores del 4m: resultado (07/12/2026)

Plan fijado antes: `plan.md` (commit `6ed23e3`). Salidas: `resultados/` (CSV por comparación, `resumen.json`), `log.txt`.
Exploratorio: no decide nada.

## Grupos (lista de 4.100, predicciones guardadas del juez)

| Mes | TP (bajas atrapadas) | FN (bajas perdidas) | FP (falsas alarmas) | BAJA+1 en lista |
| --- | --- | --- | --- | --- |
| 201907 | 386 | 270 | 3.313 | 401 |
| 201908 | 304 | 239 | 3.340 | 456 |
| 201909 | 332 | 283 | 3.397 | 371 |

Probabilidad mediana del 4m: TP 0,76 · FP 0,48 · FN 0,084 · TN 0,005.

**Nota sobre la regla del modelo chico.** `resumen.json` guarda el AUC del puntaje del 4m con "a" = 1 (FP o FN).
Para FP contra TP da 0,234: el puntaje pone a las FP **debajo** de las TP, o sea que separa con 1 − 0,234 = **0,766**.
Esa es la cifra que se compara con el modelo chico (la regla del plan habla de "separar", sin dirección).

## Parte 1: falsas alarmas contra bajas atrapadas

- **7 variables pasan el criterio** (≥ 0,60 juntos y ≥ 0,55 en cada mes): `mcuentas_saldo` (0,66),
  `mcuenta_corriente` (0,66), sus lags, `mcaja_ahorro` (0,60) y préstamos personales de hace 2 meses (0,60).
  Lectura: la baja atrapada típica está **vaciada y en rojo**: caja de ahorro en 0, saldo total −4.267 (mediana)
  contra −644 de la falsa alarma. La falsa alarma es un cliente poco activo pero que todavía tiene algo de plata.
- **Modelo chico FP contra TP: AUC 0,745**, por **debajo** del 0,766 del puntaje del 4m. **No hay patrón que agregar:**
  con estas 602 variables, el 4m ya ordena el borde de la lista mejor que un modelo hecho a medida para ese borde.
  Las variables que usa el chico (saldo, descubierto, préstamo, mora Visa) son las mismas que ya usa el 4m.

## Parte 2: bajas perdidas

- **FN contra TN: modelo chico AUC 0,81, por debajo del 0,835 del puntaje del 4m.** Tampoco hay patrón nuevo.
- Las FN **no son invisibles**: el 4m las pone muy por encima de los CONTINUA típicos (0,084 contra 0,005), pero
  debajo del corte. Están "a mitad de camino": menos activas que un CONTINUA (45 transacciones en el trimestre contra
  103; caja de ahorro 2.268 contra 13.964; sin sueldo en el banco), pero mucho más activas que una TP (13
  transacciones, caja de ahorro en 0, saldo negativo).
- **FN contra TP**: 149 variables separan; las más fuertes son plata y actividad (caja de ahorro 0,81, saldo 0,80,
  transacciones 0,76, consumo Visa 0,75). Las perdidas se van **sin haberse vaciado antes**.

## Conclusión

Se confirma la hipótesis previa: lo que el modelo pierde son clientes que todavía usan el banco cuando se van, y lo
que pone de más arriba son clientes apagados que no se van. Ni en el borde de la lista ni en las bajas perdidas
aparece información de las 602 variables que el 4m no esté usando (los dos modelos chicos quedan debajo del
puntaje del 4m). Coincide con el análisis del 1/12 (\~1/3 de las bajas se "apagan" recién en m+1).
Para la defensa: "miramos los errores y no hay patrón que agregar con estos datos".
Idea que queda, sin evidencia: algo externo a estas variables (por ejemplo, cambios de comportamiento de días dentro
del mes, que no tenemos) sería lo único que podría separar a las FN.

## Evolución mensual por grupo (agregado 07/12, pedido de KSZ; `evolucion.py`, `log_evolucion.txt`, `resultados/evolucion.csv`)

Seis meses antes del mes de la baja (k = −6) hasta ese mes (k = 0), 3 meses juntos, con R1. % que usa cada producto y
mediana entre los que lo usan. Lectura:
- **TP (atrapadas): se apagan y se endeudan.** Caja de ahorro con saldo 68 % → 30 %; sueldo 18 % → 3 %; consumo Visa
  55 % → 25 %; ctrx_quarter 38 → 16. Saldo total −97 → −4.402 y saldo de la Visa 9.160 → 21.148 (consume menos pero
  la deuda crece: dejan de pagar).
- **FN (perdidas): se van "ordenadas" y con más patrimonio.** Bajan despacio (sueldo 25 % → 19 %, Visa 75 % → 68 %,
  ctrx_quarter 61 → 46) y no se endeudan (saldo Visa 9.021 → 7.133). Son el grupo de bajas con más inversiones y
  dólares: plazo fijo 7,8 % (TP 3,2 %), dólares 46 % (TP 26 %), inversión 2 el 3,3 % (TP 0,8 %).
  Lo único que se mueve de forma visible es **cerrar el plazo fijo: 7,8 % → 4,9 %** mientras los CONTINUA quedan en 12 %,
  y el saldo total que se reduce a la mitad en el último mes (2.803 → 1.347). Pero son pocos clientes (~60 con plazo fijo).
- **FP (falsas alarmas): como las TP en versión suave** (todo se achica, pero sin endeudarse ni irse).
- Ideas de variables que salen de acá ya se probaron en otra forma y empataron: tendencia de 6 meses (descartada),
  recencia y máximos (empate), lag 3 (empate). Lo nuevo sería "cerró un producto de inversión en los últimos meses",
  que afecta a muy pocas bajas.
- Cuidado: transferencias recibidas cambian de definición en 201906 (antes casi todo 0) y agosto 2019 tuvo la
  devaluación posterior a las PASO (sube la venta de dólares en todos los grupos).

## Saldo de tarjeta + dólares vendidos (09/12, pedido de KSZ)

Script `tarjeta_dolares.py`, log `log_tarjeta_dolares.txt`, tabla `resultados/tarjeta_dolares.csv`. Hipótesis de KSZ:
en las bajas perdidas la suma va subiendo con los meses. Mediana de la suma entre los que tienen algo, k = −6 → 0:
FN 11.473 → 8.977 (−22 %); TN 14.795 → 17.025 (+15 %); FP 4.994 → 1.709; TP 13.096 → 31.898. Por cliente, respecto
de k = −6: FN subió el 43 % y bajó el 39 % (plano); TN subió el 59 %. Los dólares vendidos son montos chicos (promedio
~150 contra ~30.000 de tarjeta): la suma es casi toda tarjeta. Venta de dólares: FN 7,9 % → 9,0 %, TN 12 % → 16 %.
**No se confirma:** en las perdidas la suma no sube (baja en la mediana) y sube más en los CONTINUA de afuera. Descartada,
no se prueba contra el 4m. Las que sí suben son las bajas atrapadas (dejan de pagar la tarjeta), que el modelo ya ve.
