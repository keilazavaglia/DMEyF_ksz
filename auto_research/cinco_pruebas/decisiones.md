# Cinco pedidos (+ 6 y 7) contra el modelo 4m + R1: resultados y decisiones (09/12/2026)

Plan y regla commiteados antes de correr: `55ae2fb` (1–5), `9ba8954` (6 y arreglo del RF), `9f5746e` (7).
Juez de siempre: julio, agosto y septiembre 2019, 10 semillas pareadas contra el modelo 4m guardado. Control de
reproducción: diferencia 0,00. Octubre no se miró. Corrido en serie en la PC de KSZ. Números en `resultado.json`.

| # | Variante | Δ meseta jul / ago / sep (M) | Media | Δ a 3.900 | Δ AUC | Tiempo de train (10 sem., 2 ventanas) | Resultado |
|---|---|---|---|---|---|---|---|
| 1 | Montos en dólar blue de fin de mes | −3,1 / −20,9 / −7,6 | **−10,54** | −8,8 | −0,0031 | 9 min | descartado |
| 3 | Recencia × 0,8 | −1,8 / −1,1 / +0,9 | −0,69 | −1,5 | −0,0001 | 9 min | empate |
| 3 | Recencia × 0,9 | −1,8 / −0,4 / +1,4 | −0,27 | 0,0 | −0,0002 | 9 min | empate |
| 2c | Canaritos, corte ~84 % (61–69 variables) | −6,5 / −8,0 / −2,9 | **−5,83** | −2,6 | −0,0046 | 6 min (+3,5 selección) | descartado |
| 2c | Canaritos, sobre el mejor (41–44 variables) | −13,3 / −12,1 / −9,0 | **−11,46** | −11,0 | −0,0069 | 2 min | descartado |
| 5 | RF por permutación (313–335 variables) | −3,8 / −0,8 / +1,8 | −0,93 | +0,7 | −0,0011 | 6 min (+12 selección) | empate |
| 2b | dart (550 árboles) | −8,5 / −1,5 / −4,8 | **−4,94** | −1,8 | −0,0027 | 59 min | descartado |
| 2a | Optuna 10 dimensiones | −1,2 / −0,8 / +4,1 | +0,72 | +1,1 | −0,0004 | 12 min (+64 búsqueda) | empate |
| 6 | + percentil del mes de los montos | −1,7 / −0,7 / +2,0 | −0,14 | +2,6 | 0,0000 | 10 min | empate |
| 7 | + delta en log de los montos | +0,2 / −2,7 / +2,2 | −0,08 | +7,0 | +0,0001 | 11 min | empate |

Referencia (modelo 4m): ~9 min las dos ventanas con 10 semillas. Ninguna DUDOSA. **Nada se mantiene: el modelo 4m
sigue igual y el pipeline no cambia.**

## Lectura

- **Dólares: pierde fuerte, casi todo en agosto (−20,9 M; a 3.900, −26,4 M).** En agosto el blue saltó de 45 a 63
  con las PASO. En dólares, el saldo de casi todos los clientes "cae" ~30 % ese mes, así que los deltas y los
  niveles en dólares de agosto se parecen a los de un cliente que se está yendo, y el modelo (entrenado con
  marzo–junio, sin saltos) se confunde. Los clientes viven en pesos: su comportamiento no cambia porque el dólar
  suba. Confirma lo del IPC: un número por mes para todos los montos no ayuda, y si salta, daña.
- **Recencia: empate con los dos factores.** Con el 73, × 0,8 había dado −2,27 M (descartado). Con el 4m, −0,69 y
  −0,27. Los 4 meses de la ventana aportan parecido; no hay nada que ganar descontando los viejos.
- **Canaritos (selección): pierde, y más cuanto más duro el corte.** Con 120 canaritos y el modelo 4m quedan 41–69
  variables de 602; el modelo con eso pierde 6–11 M. Las variables "debajo del ruido" una por una suman algo
  juntas (sobre todo lags y deltas que se reparten la señal). Igual que las it. 6 y 16. La versión de clase
  (zLightGBM, que frena el árbol cuando elige un canarito) no se probó: necesita compilar un LightGBM modificado
  (no se instala nada sin permiso de KSZ; posible en la VM).
- **RF por permutación: empate (−0,9 M) con la mitad de las variables (313–335).** El RF dice que ~45 % de las
  variables no aportan, y sacarlas no cambia la ganancia. Igual que "variables del 95 %": palanca de tiempo si
  hiciera falta (train ~6 min contra ~9), no de ganancia. Las top del RF son las de siempre: `ctrx_quarter`,
  `Visa_status`, `ctarjeta_visa_transacciones`, `mtarjeta_visa_consumo`, `mpayroll`, `mcaja_ahorro`.
- **dart: pierde (−4,9 M) y tarda 6,5 veces más** (59 min las dos ventanas): no entraría en los 15 min por mes
  aunque ganara.
- **Optuna 10 dimensiones: empate (+0,72 M).** Interacciones (pedido de KSZ): la búsqueda bajó `min_data_in_leaf`
  de 183 a ~80 y compensó con `lambda_l2` ~0,2 y `min_gain_to_split` ~0,3; o sea, cambió un freno por otro.
  `max_delta_step` quedó apagado en los 5 mejores (en 93 de 100 intentos), `lambda_l1` y `min_sum_hessian` casi
  en cero. En junio el elegido daba +6 M sobre el 4m; en el juez, +0,7: la ventaja de la búsqueda no se traslada.
  Tarda ~1,4 veces más (440 árboles contra 275). Los nuevos no aportan sobre los 5 que ya teníamos.
- **Percentil (sin sacar el nominal) y delta en log: empate (−0,1 M).** Dentro de un mes el percentil ordena igual
  que el monto; el delta en log ordena casi igual que el relativo. Los árboles no ven información nueva.
- **Ojo con el Δ a 3.900 del delta en log (+12,1 / +1,1 / +7,7 M).** Mirado en otros cortes salta: a 4.100,
  +2,2 / −1,1 / +7,7; a 3.500, +4,4 / −3,3 / +2,2. Una diferencia de 5–10 BAJA+2 en un solo punto de la lista
  cambia de signo moviendo el corte 200 clientes. Por eso la regla usa la meseta (promedio alrededor del óptimo) y
  no un corte fijo: el +7,0 a 3.900 es ruido de un punto, no una mejora.

## Autocrítica

- 10 variantes contra la misma referencia: si alguna hubiera ganado por poco, habría que re-juzgarla con otras
  semillas (previsto en el plan; no hizo falta).
- Dólares: el supuesto "todos los montos están en pesos" no se verificó contra el diccionario; si alguno ya estaba
  en dólares, se dividió dos veces. No cambia la lectura (la pérdida está en agosto y es general).
- La selección por RF usó el 4.º mes del train como validación: no toca los meses del juez, pero ese mes sí está en
  el train del modelo final (no es fuga hacia el juez).
- El modelo 4m sigue en meseta: más de 30 pruebas contra él o el 73 sin mejora.
