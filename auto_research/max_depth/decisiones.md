# max_depth sobre el 73: resultado (03/12/2026)

Plan: `plan.md` (commits 4f37899 y 5fc1089, antes de correr). Números: `resultado_md10.json`, `resultado_md14.json`,
`profundidades_resumen.json`, logs `log_*.txt`.

## Paso 1: profundidad del 73
Control: el 73 reentrenado reproduce `iteraciones/073/pred_201908.csv` (diferencia máxima 4e-16).
2.000 árboles (5 semillas x 400): profundidad mediana 22 (p10 16, p90 31, máxima 45); ninguno menor que 12;
todos con 122 hojas. Se hacen más hondos con el boosting (mediana 16 en los primeros 50, 27 en los últimos 50).
Caso B del plan: se prueban 10 y 14.

## Paso 2: contra el 73 (regla de 3 meses, 2019)
| | Δ julio | Δ agosto | Δ sept | Δ media | Δ corte 3.900 medio | Δ top5k medio | hojas mediana | Resultado |
|---|---|---|---|---|---|---|---|---|
| max_depth 10 | +0,6 M | −5,0 M | −0,3 M | −1,6 M | −4,8 M | +3,7 | 83 | empate |
| max_depth 14 | +0,7 M | −3,1 M | −0,6 M | −1,0 M | −1,8 M | +2,0 | 122 | empate |

AUC: prácticamente igual al 73 en los tres meses (diferencias ≤ 0,001).

**Resultado: empate las dos** (media dentro de ±1,9 M). Las dos pierden en 2 de 3 meses (agosto y septiembre):
según la regla fijada antes, **no se re-busca max_depth con Optuna por ahora**. El 73 queda sin límite de profundidad.

## Lectura honesta
- La dirección es en contra, no neutra: media negativa en las dos, y en el corte fijo 3.900 pierden en 5 de 6.
  Es chico frente al ruido (margen 1,9 M), pero no hay señal a favor.
- max_depth 10 no cambió solo la forma: con 10 niveles la mayoría de los árboles no llega a 122 hojas (mediana 83),
  así que también achicó el árbol. max_depth 14 sí mantuvo las 122 hojas (72 % de los árboles) y es la prueba
  más limpia de "solo forma": también empata hacia abajo.
- Límite (fijado en el plan): los demás hiperparámetros se eligieron sin límite de profundidad; esto no prueba que
  un modelo re-afinado con max_depth no pueda ganar, solo que no hay indicio para gastar esa búsqueda.
- Octubre no se miró. Nada cambia en el pipeline.
