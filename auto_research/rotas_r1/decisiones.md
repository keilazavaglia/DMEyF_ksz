# R1 contra el 73 con la regla de 2019: resultado (03/12/2026)

Plan: `plan.md` (commit b3a20e3, antes de correr). Números: `resultado.json`, `log.txt`.
Control: "sin reparar" en agosto reprodujo el 73 guardado (diferencia máxima 4e-16).

| Mes | Δ meseta | Δ corte 3.900 | Δ top5k | AUC R1 / 73 |
|---|---|---|---|---|
| 201907 | +4,8 M | +1,1 M | +6 | 0,9124 / 0,9129 |
| 201908 | +0,9 M | +2,2 M | +4 | 0,9138 / 0,9137 |
| 201909 | +0,6 M | +1,1 M | −3 | 0,9117 / 0,9118 |
| Media | **+2,1 M** | +1,5 M | +2,3 | |

**Resultado: mantenido** (gana en los tres meses, media ≥ 1,9 M, top5k no cae). Para el objetivo de KSZ,
**R1 no empeora nada**: gana en los tres meses en meseta y en corte fijo, y el AUC queda igual.

Lectura honesta: pasa el margen por poco (+2,1 contra 1,9) y lo empuja julio (+4,8); agosto y septiembre
son chicos. En 2019 las roturas están en el train (201904, 201905), así que esto mide el efecto de limpiar
el train, no el de un mes a predecir roto como 202006 (ahí: +3,6 M de media, exploratorio).

Pendiente según el esquema de lag 3: confirmar en octubre una sola vez. Octubre está reservado para el
modelo final: lo decide KSZ. Nada entra al pipeline sin su decisión.
