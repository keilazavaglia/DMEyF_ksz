# Tickets de todos los productos y rojo ÷ deuda, contra el modelo 4m (plan fijado ANTES de correr)

07/12/2026. KSZ eligió las ideas 1 y 3 ("le veo más potencial"). Dos pruebas en serie, cada una contra el 4m.

- **tickets:** monto ÷ cantidad del mes en 20 productos (Visa, Master, débito, sueldo, débitos automáticos de
  tarjetas, pagos, transferencias, extracciones, cheques, forex, cajeros). Vacío si la cantidad es 0. 20 columnas.
  Hipótesis: el mapa de relaciones mostró que, entre los que usan un producto, cantidad y monto dicen cosas distintas,
  y el modelo no tiene el cociente armado. Solo el mes (los lags y deltas de las partes ya están).
- **rojo_deuda:** descubierto ÷ (descubierto + saldo Visa + saldo Master), con lag 1 y 2 y diferencias. 5 columnas.
  Hipótesis: separa al que debe en la cuenta (las bajas atrapadas) del que debe en la tarjeta (uso normal).

**Regla (la vigente):** jul/ago/sep 2019, 10 semillas pareadas. Mantenido = gana 3 meses, media ≥ +1,9 M y top-5000
≥ −5; empate = |media| < 1,9 M; descartado = lo demás. Son dos pruebas: una que pase justo se toma como empate hasta
confirmarla en otro mes.

**Autocrítica:** el ticket de débitos (−0,18 M) y cuatro versiones de deuda empataron; lo esperable es empate. Los
árboles ya combinan monto y cantidad en ramas. Alternativa no elegida: tickets con lags y deltas (100 columnas).

Tiempo: control \~5 min + \~12 min cada una = \~30 min. Sin octubre ni 2020; el pipeline no se toca.

## Resultado (07/12)

Control: diferencia 0.
- **tickets: empate**, +0,56 M (+1,5 / −1,7 / +1,9); a 3.900 +3,67 M; Δ AUC +0,0001; top-5000 −0,3.
- **rojo_deuda: empate**, +0,29 M (+1,7 / −0,5 / −0,3); a 3.900 +3,30 M; Δ AUC +0,0001; top-5000 +1,3.
Se mantiene el 4m.
