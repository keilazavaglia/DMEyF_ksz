# Bagging de las bajas: resultado (03/12/2026)

Plan: `plan.md` (commit a6524d4, antes de correr). Números: `resultado.json`, `log.txt`.
Control: las semillas 100–104 del 73 reentrenado reproducen el 73 guardado en julio, agosto y septiembre (3e-16).

10 semillas (100–109), pareado. Δ de ganancia meseta en millones.

| | Julio | Agosto | Sept | **Media** | Corte 3.900 (media) | Top5k (media) | Resultado |
|---|---|---|---|---|---|---|---|
| A (pos 1, neg 0,10) vs 73 | +1,89 | −0,28 | −0,99 | **+0,20** | −1,83 | +4,3 | empate |
| B (A + CONTINUA x10) vs 73 | −1,14 | −1,35 | +0,59 | **−0,63** | +1,10 | +3,7 | empate |
| B vs A (solo el peso 10; no decide) | −3,02 | −1,07 | +1,58 | −0,84 | +2,93 | −0,7 | empate |

AUC: A baja un poco en julio y agosto (−0,0004 y −0,0007); B queda igual al 73.

**Resultado: empate las dos.** Ninguna gana en los tres meses y los signos cambian de mes a mes: no hay dirección.
El 73 queda como está (pos 0,732 / neg 0,0732, CONTINUA peso 1).

## Lectura
- Ver todas las bajas en cada árbol (A) no suma ni resta: el sorteo de bajas del 73 no está tirando información útil.
- Devolver el balance real con peso 10 (B) tampoco cambia la ganancia. La pista del otro grupo ("submuestrear
  CONTINUA empeora") no se reproduce acá: en nuestro modelo el undersampling por árbol con r = 0,1 funciona como
  ahorro de cómputo sin costo de ganancia, con o sin compensar el peso.
- Límite: no se re-afinaron árboles ni learning_rate para A y B. Octubre no se miró. Nada cambia en el pipeline.
