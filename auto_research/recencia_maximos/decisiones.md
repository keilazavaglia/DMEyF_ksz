# Prueba 2: recencia y máximos — resultado (05/12/2026)

Plan y regla fijados antes: `plan.md` (commit `e253ecb`); 2020: `exploratorio_2020/recencia_maximos/plan.md`
(`3327825`). Control: el modelo 4m semilla 100 reproduce el guardado (diferencia 0).

## 2019 (oficial, decide): EMPATE

Modelo 4m + 20 columnas (10 de meses seguidos en cero, 10 de valor ÷ máximo de 6 meses) contra el modelo 4m,
10 semillas pareadas.

| Mes | BAJA+2 | Δ meseta | Δ a 3.900 | Δ ganancia máx. | % de la máxima a 3.900 (nuevo / 4m) | AUC nuevo / 4m | Δ AUC pareado (media ± desvío) | Recall 3.900 (nuevo / 4m) | Precisión 3.900 |
|---|---|---|---|---|---|---|---|---|---|
| 201907 | 656 | +0,22 M | +2,2 M | +1,0 M | 43,9 % / 43,5 % | 0,9132 / 0,9132 | −0,00002 ± 0,00116 | 0,576 / 0,573 | 0,097 / 0,096 |
| 201908 | 543 | +0,98 M | 0,0 M | +0,4 M | 38,4 % / 38,4 % | 0,9154 / 0,9143 | +0,00105 ± 0,00114 | 0,554 / 0,554 | 0,077 / 0,077 |
| 201909 | 615 | +3,44 M | +7,7 M | +4,0 M | 39,6 % / 38,4 % | 0,9136 / 0,9123 | +0,00135 ± 0,00119 | 0,545 / 0,533 | 0,086 / 0,084 |
| **Media** | | **+1,55 M** | +3,3 M | +1,8 M | | | +0,0008 | | |

- Gana los 3 meses, pero la media (+1,55 M) no llega a +1,9 M → **empate**. Peor mes: julio (+0,2 M).
- **No es DUDOSO:** el Δ AUC no supera 2 desvíos entre semillas en ningún mes (julio ≈ 0).
- **Importancia (gain, semilla 100):** las de máximo se usan mucho: `ctrx_quarter_ratiomax6` es la variable n.º 1
  de 622 en ago/sep (12 % del gain) y n.º 10 en julio; `mcuentas_saldo`, `mpayroll`, `mcaja_ahorro` y
  `mtarjeta_visa_consumo` ÷ máximo, entre los puestos 11 y 38. Las de meses en cero casi no se usan (puesto
  > 100). `Visa_mpagospesos_ratiomax6`, `cmobile_app_trx_mesescero` y `mtransferencias_recibidas_ratiomax6`: 0.
  Archivos: `C:/Users/keila/datos/recencia_maximos/importancia_*.csv`.

## 2020 (exploratorio, no decide): NO GANA

Contra el modelo 4m de 4 meses guardado (202001–04), con historia completa de 6 meses en todos los meses de train.

| Mes | BAJA+2 | 4m a 3.900 | Nuevo a 3.900 | Δ | Máx. curva 4m / nuevo | AUC 4m / nuevo |
|---|---|---|---|---|---|---|
| 202001 | 521 | 264,6 | 261,3 | −3,3 | 271,3 / 261,9 | 0,9403 / 0,9404 |
| 202002 | 213 | 34,7 | 35,8 | +1,1 | 65,0 / 61,4 | 0,9515 / 0,9509 |
| 202003 | 398 | 164,5 | 160,1 | −4,4 | 170,0 / 173,0 | 0,9440 / 0,9448 |
| 202004 | 524 | 187,6 | 182,1 | −5,5 | 187,6 / 188,5 | 0,9317 / 0,9319 |
| **Media** | | | | **−3,0 M por mes** (gana 1 de 4) | | |

## Lectura

- La hipótesis de "la historia corta de 2019 la frena" **no se confirma**: con historia completa (2020) pierde
  3 de 4 meses a 3.900. El AUC prácticamente no cambia en ningún lado (±0,001).
- El modelo usa mucho las columnas de máximo, pero lo que aportan ya estaba casi todo en lag 1–2 y los deltas
  relativos: el modelo las prefiere para cortar, sin ordenar mejor a las BAJA+2.
- La ganancia a 3.900 en 2019 (+3,3 M) depende sobre todo de septiembre (+7,7 M): a 3.900 la ganancia se
  mueve de a 1,1 M por cada BAJA+2 que entra o sale de la lista, así que es más ruidosa que la meseta.

## Decisión

**No entra al pipeline: empate en 2019 que no se confirma en 2020.** El modelo 4m sigue igual.
Queda anotado como el empate más favorable de las pruebas de variables (gana los 3 meses del juez), por si más
adelante se prueba una versión reducida (solo las 5 de máximo más usadas), que sería otra prueba con su plan.
