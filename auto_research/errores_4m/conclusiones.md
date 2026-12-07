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
