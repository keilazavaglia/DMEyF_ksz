# Prueba de caos con julio 2020: resultados (08/12/2026)

Plan y predicciones fijados antes de correr: `plan.md` (commit `a7c2d9c`). Script: `caos.py`. Datos crudos de cada
caso: `resultados.jsonl`. Todo corrió en la copia aislada `C:/Users/keila/datos/pipeline/caos/` (estado de junio);
el pipeline y su almacén real no se tocaron.

**Control:** el julio sano corrido dos veces en la copia (con los modelos guardados y con S1 reentrenando) dio
**exactamente la lista real** de `pipeline/output/churn_202007.csv` (100 % y 100 %). Ruido = 0, así que "lista igual"
es ≥ 99 % de los 4.100 en común. Cada corrida sana tarda 1,2 min en la copia (los modelos de julio ya estaban
entrenados); con reentreno de S1, 6 min.

Veredictos (criterios del plan): **Bien** = detecta y sigue, o la falla es inocua · **Silencioso** = la lista
cambia > 1 % sin alerta grave que nombre el problema · **Frena** = no sale lista.

## Tabla

| # | Falla | Qué pasó | Alerta | Lista = real | Veredicto | Predicción |
|---|---|---|---|---|---|---|
| 1 | Separador `;` | Se frena | grave: "una sola columna: ¿el separador no es coma?" | sin salida | **Frena** | acertada |
| 3 | BOM de Excel | Sigue (DuckDB lo ignora) | — | 100 % | Bien | era "?" |
| 5 | Sin encabezado | Se frena | grave: "falta la columna clave numero_de_cliente" | sin salida | **Frena** | acertada |
| 9 | Una fila con un campo de más | **Error de lectura**: una sola fila tira el mes entero | grave: error inesperado (CSV Error on Line 77388) | sin salida | **Frena** | era "?" |
| 10 | Cortado a mitad de una fila | Error de lectura (la última fila incompleta) | grave: error inesperado | sin salida | **Frena** | era "?" |
| 11 | La mitad de los clientes | Sigue con 77.386 clientes | **ninguna** | 31 % | **Silencioso** | acertada |
| 18 | Llega `202007.csv.gz` | No arranca: "no hay archivos nuevos" | **ninguna** (no hay corrida) | sin salida | **Frena (sin aviso)** | acertada |
| 20 | Junio reenviado como julio | Se frena | grave: "este archivo ya se procesó (202006.csv)" | sin salida | **Frena** | acertada |
| 23 | Se corta la corrida y se relanza | Relanzada, sigue desde donde quedó | — | 100 % | Bien (*) | acertada |
| 24 | Falta `ctrx_quarter` | La crea vacía, la marca rota y la repara con junio | grave: faltante + rota (top) | 95,8 % | Bien | acertada |
| 28 | Viene `clase_ternaria` | La ignora | aviso: "trae clase_ternaria: se ignora" | 100 % | Bien | acertada |
| 32 | Datos corridos una columna | Sigue | aviso: 1 rota (active_quarter) + faltantes inesperados | 16 % | **Silencioso** | acertada |
| 33 | `mcaja_ahorro` ↔ `mcuenta_corriente` | Sigue | **ninguna** | 92 % | **Silencioso** | acertada |
| 34 | Coma decimal en `mcaja_ahorro` | 93 % de los valores quedan vacíos | aviso: no numéricos + faltantes | 93 % | **Silencioso** (solo aviso) | acertada |
| 37 | Enteros escritos `12.0` | Sigue | — | 100 % | Bien | acertada |
| 41 | `#N/A`, `-`, `#¡VALOR!` en el 5 % de 2 top | Quedan vacíos | aviso: no numéricos | 98,8 % | Bien (cambio chico) | acertada |
| 43 | `Inf` en el 1 % de `mcaja_ahorro` | Sigue, sin romper nada | **ninguna** | 99,9 % | Bien (inocuo) | era "?" |
| 44 | Montos ÷ 1.000 | Sigue | **ninguna** (el PSI salta todos los meses) | 34 % | **Silencioso** | acertada |
| 46 | `Visa_status` + 1 | Sigue | **ninguna** | 93 % | **Silencioso** | acertada |
| 48 | `ctrx_quarter` toda vacía | Rota, reparada con junio | grave: rota (top) | 95,8 % | Bien | era "?" |
| 49 | 30 % de vacíos en las 20 top | Sigue | aviso: faltantes inesperados | 74 % | **Silencioso** (solo aviso) | acertada |
| 51 | 10 % de ids en notación científica de 6 cifras | 15.108 ids mal leídos; 390 chocan con otro cliente | aviso (ids que no estaban) + grave (repetidos) | 70 % | Detecta, lista dañada (**) | acertada |
| 53 | 500 filas repetidas | Queda la primera de cada cliente | grave: repetidos | 100 % | Bien | acertada |
| 57 | Todos los ids renumerados | Sigue; todos los clientes "nuevos" | solo un aviso indirecto (corte) | **0 %** | **Silencioso** | acertada |
| 59 | foto_mes 202006 | Se frena | grave: "se llama 202007.csv pero foto_mes trae [202006]" | sin salida | **Frena** | acertada |
| 60 | foto_mes `202007.0` (extra) | Sigue | — | 100 % | Bien | acertada |
| 61 | foto_mes `2020-07` (extra) | Se frena | grave: "foto_mes trae []" | sin salida | **Frena** | acertada |
| 63 | foto_mes vacío en el 5 % | Descarta 7.676 clientes (sin predicción) | aviso: "filas de otros meses: None" | 79 % | **Silencioso** (solo aviso) (**) | acertada |
| 64 | 10 veces más filas | Sigue; salida a los 9,7 min, corrida 14,4 min | **ninguna** | 47 % | **Silencioso** (entra en 15 min) | era "?" |
| 66 | Sin referencia de calidad (extra) | Sigue | grave: falta la referencia | 100 % | Bien (KSZ decidió que frene) | acertada |
| 66b | Sin referencia + `ctrx_quarter` vacía (extra) | **La rotura no se detecta ni se repara** | grave: falta referencia + aviso faltantes | 92 % | Silencioso para la rotura | acertada |

(*) La corrida cortada queda en la base como **"en_curso" para siempre** (el tablero la muestra así).
(**) Además **contaminan la medición de mayo**: los clientes que "faltan" en julio pasan a BAJA+2 de mayo. Ganancia
de mayo registrada (S1): real 241,5 M con 566 BAJA+2; caso 11: 2.608,7 M (73.640 BAJA+2); 51: 614,4 M (15.036);
57: 4.038,7 M (149.740); 63: 419,7 M (7.935). Y S1 reentrena con esas clases falsas.

## Resumen

- **Se frena en 8 de 31** (1, 5, 9, 10, 18, 20, 59, 61): todos son de formato o de llegada del archivo, y todos son
  frenos de Jaqui que no cambiamos. Dos (9 y 10) ni siquiera son un freno pensado: es un **error de lectura** por
  una sola fila mal formada. El 18 no deja ni una alerta.
- **Silenciosos en 11** (y el 51 detecta, pero la lista sale igual de dañada): la lista cambia mucho sin alerta grave (peores: 57 con 0 %, 32 con 16 %, 11 con 31 %,
  44 con 34 %, 64 con 47 %). Falta controlar **cuántos clientes llegan**, **cuántos estaban el mes pasado**, la
  **escala** de los montos y si los valores de cada cliente **se parecen a los del mes anterior**.
- **Bien en 11**: ids repetidos, columna faltante o vacía (se repara), clase que sobra, BOM, `.0`, `Inf`, corte y
  relanzamiento.
- **Ganancia (exploratorio, clase real de julio del crudo, `ganancia_exploratoria.py`):** romper `ctrx_quarter`
  no la baja: real 190,9 M (276 BAJA+2), caso 48 197,5 M (282), caso 66b 193,1 M (278). Diferencias de 2 a 6
  clientes: ruido de un mes.
- Predicciones: las 25 que tenían predicción se cumplieron; las 6 dudosas se resolvieron así: 3 sigue, 9 y 10 se
  frenan, 43 es inocuo, 48 se repara, 64 entra en 15 min.

Arreglos propuestos: `cambios_propuestos.md`.
