# Cinco parámetros de LightGBM sin mirar, contra el 73: resultado (04/12/2026)

Plan: `plan.md` (commits c467603 y 461d44a, antes de correr). Números: `resultado.json`, `log.txt`.
Control: el 73 sin cambios reprodujo el guardado (diferencia 0,0).

10 semillas (100–109), contra el 73 con las mismas semillas. Δ ganancia meseta en millones.

| Variante | Julio | Agosto | Sept | **Media** | Corte 3.900 (media) | Resultado |
|---|---|---|---|---|---|---|
| path_smooth = 50 | +0,12 | −1,21 | −0,80 | **−0,63** | −2,57 | empate |
| extra_trees, 400 árboles | −12,53 | −11,13 | −6,95 | **−10,20** | −9,90 | descartado |
| extra_trees, 800 árboles | −7,96 | −8,57 | −4,36 | **−6,97** | −5,87 | descartado |
| feature_fraction_bynode = 0,5 | −0,45 | −2,55 | −1,69 | **−1,57** | −0,73 | empate |
| max_bin = 63 | −1,55 | −1,22 | −0,57 | **−1,11** | −0,37 | empate |

AUC: path_smooth igual o apenas mejor (+0,0001 a +0,0005); extra_trees baja (hasta −0,004 en julio); el resto ≈ igual.

**Resultado: ninguna se mantiene.** extra_trees descartado (400 y 800 árboles); path_smooth, bynode y max_bin 63
empatan, todos con media negativa. El 73 queda como está.

## Lectura
- **extra_trees pierde mucho**: los umbrales exactos importan en este problema. Con 800 árboles pierde menos (−7,0 contra
  −10,2): la cantidad de árboles explica una parte, no todo.
- **path_smooth** es el más cerca de cero (−0,6 M, julio apenas positivo, AUC igual o mejor): suavizar las hojas chicas no
  hace daño, pero tampoco suma. Las ramas hondas del 73 no parecen estar sobreajustando.
- bynode y max_bin 63: empates hacia abajo, sin señal.
- Con max_depth, bagging, Optuna de forma, BAJA+1 y el modelo de bajas, son 6 pruebas sobre hiperparámetros y forma
  de entrenar sin ninguna mejora: el 73 está en una meseta. Octubre no se miró. Nada cambia en el pipeline.
