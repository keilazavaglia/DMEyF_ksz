# BAJA+1 con menos importancia: resultado (03/12/2026)

Plan: `plan.md` (versión 1 commit bed4c3c; versión 2 commit 1ae9e98, antes de correr variantes).
Versión 1 frenada por el control: cross_entropy apaga el undersampling por clase (`log_control_cross_entropy.txt`).
Versión 2 (etiqueta blanda armada con binary duplicando BAJA+1). Control: el dataset sin duplicar reproduce el 73
(diferencia 0,0). Números: `resultado.json`, `log.txt`.

10 semillas (100–109), contra el 73 con las mismas semillas. Δ ganancia meseta en millones.

| | Julio | Agosto | Sept | **Media** | Corte 3.900 (media) | Top5k (jul/ago/sep) | Resultado |
|---|---|---|---|---|---|---|---|
| soft 0,5 | −5,84 | +1,08 | −2,06 | **−2,27** | −1,47 | −6 / +2 / +7 | descartado |
| soft 0,3 | −8,63 | +0,30 | −2,24 | **−3,52** | −0,73 | −10 / +5 / +4 | descartado |
| peso 0,3 | −5,01 | +1,77 | −2,02 | **−1,75** | −2,20 | −6 / +4 / +4 | empate |
| soft 0,3 vs peso 0,3 (no decide) | −3,63 | −1,47 | −0,22 | −1,77 | +1,47 | | |

AUC: las tres bajan un poco (hasta −0,0013).

**Resultado: ninguna se mantiene.** soft 0,5 y soft 0,3 descartadas; peso 0,3 empata, pero hacia abajo (media −1,75 M,
pierde julio y septiembre). El 73 queda con BAJA+1 = 1.

## Lectura
- Patrón claro: bajarle importancia a BAJA+1 **pierde en julio** (−5 a −9 M) y septiembre (~−2 M), y gana poco en
  agosto (+0,3 a +1,8 M). Si se hubiera mirado solo agosto (como el otro grupo), parecía una mejora.
- Cuanto menos cuenta BAJA+1 (soft 0,3 la que menos), peor: BAJA+1 enseña patrones de deterioro que sirven para
  encontrar BAJA+2. Con el peso 2 de BAJA+2 en el 73 ya está el balance que conviene.
- Etiqueta blanda contra peso, con el mismo 0,3: la etiqueta es algo peor (−1,8 M).
- El +8 M del otro grupo (Ema, peso 0,3) fue sobre otro modelo (sin peso de BAJA+2) y medido solo en agosto.
- Octubre no se miró. Nada cambia en el pipeline.
