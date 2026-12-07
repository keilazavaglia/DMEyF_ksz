# Saldo y consumo de tarjeta sobre el límite, contra el modelo 4m (plan fijado ANTES de correr)

07/12/2026. Pregunta de KSZ ("¿saldo o consumo Visa sobre límite hicimos?" → "ok"). Nunca se probó sola: en la
primera competencia entró en un paquete de \~20 variables (z013, −2,7 M) y quedó anotado "reprobar sola".

- **Variante:** para Visa y Master, saldo ÷ límite y consumo ÷ límite (vacío si no tiene límite), con lag 1 y 2 y
  diferencias 1 y 2. 20 columnas, después de R1.
- **Hipótesis:** cuánto usa de su tarjeta, en relación a lo que puede, separa mejor que el monto suelto; el que se va
  deja de usarla (consumo ÷ límite cae) o la deja de pagar (saldo ÷ límite sube). Además no depende de la inflación.
- **Regla (la vigente):** jul/ago/sep 2019, 10 semillas pareadas. Mantenido = gana 3 meses, media ≥ +1,9 M y
  top-5000 ≥ −5; empate = |media| < 1,9 M; descartado = lo demás.
- **Autocrítica:** en el mapa de relaciones el cociente separa un poco menos que sus partes (consumo ÷ límite AUC 0,776
  contra 0,786) y el modelo ya tiene las partes con lags y deltas. Lo esperable es empate.
- **Alternativa no elegida:** solo el mes (4 columnas); se suman lag y diferencias porque la idea es el cambio de uso.

Tiempo: control \~5 min + variante \~12 min. Corre después de tickets y rojo ÷ deuda, en serie. Sin octubre ni 2020.

## Resultado (07/12)

Control: diferencia 0. **Empate**, +0,30 M (+0,7 / +0,4 / −0,2); a 3.900 +0,37 M; Δ AUC −0,0001; top-5000 +0,7.
Gana julio y agosto por poco y pierde septiembre. Se mantiene el 4m.
