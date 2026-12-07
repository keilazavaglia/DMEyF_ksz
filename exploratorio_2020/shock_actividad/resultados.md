# ¿Los que se quedan cambian su actividad en los shocks? (07/12/2026, descriptivo, exploratorio)

Script `descriptivo.py`, log `log.txt`, tabla `evolucion_continua.csv`. CONTINUA en 2019, todos en 201911–202009
(el 99 % sigue), con R1. Sin 201910.

| | 201907 | **201908** | 201909 | 202002 | 202003 | **202004** | 202005 | 202006 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctrx_quarter (mediana) | 102 | 102 | 103 | 102 | 96 | 90 | 87 | 56 |
| % usa cajas | 28,4 | 31,3 | 31,1 | 24,6 | 20,6 | **3,5** | 8,7 | 8,6 |
| % usa cajeros | 46,9 | 47,1 | 47,1 | 45,0 | 42,5 | **31,6** | 35,5 | 34,9 |
| % vende dólares | 16,4 | 14,5 | 17,2 | 4,1 | 4,8 | 15,0 | 26,0 | 31,1 |
| % transfiere | 40,0 | 36,8 | 37,3 | 41,5 | 43,2 | 49,9 | 52,2 | 54,8 |
| Dólares en caja (mediana) | 17.489 | **22.694** | 12.197 | 7.816 | 7.562 | 7.993 | 12.554 | 16.348 |

- **Agosto 2019:** la actividad de los que se quedan casi no cambia (transacciones, cajeros, venta de dólares
  igual). Lo único que salta es el saldo en dólares (sube en julio-agosto y cae a la mitad en septiembre). El shock
  de comportamiento es chico.
- **Cuarentena 2020:** shock grande en los que se quedan: cajas 25 % → 3,5 %, cajeros 45 % → 32 %, transacciones del
  trimestre 102 → 87 (56 en 202006, mes con 43 variables rotas), y pasan a transferir y vender dólares.
- Conclusión: "delta del cliente − delta mediano del mes" tiene sentido sobre todo para 2020; en el juez de 2019
  casi no habría nada que corregir, así que lo esperable ahí es empate.
