| Caso | Falla | Estado | Salida | % lista = real | Alertas (gravedad: chequeo) | min |
|---|---|---|---|---|---|---|
| C0a | julio sano | ok | OK | 100.0 | info: ids_notacion_cientifica | 1.4 |
| C0b | julio sano | ok | OK | 100.0 | info: ids_notacion_cientifica | 6.0 |
| 1 | separador ; | detenida | sin salida | None | grave: leer_archivo | 0.0 |
| 3 | BOM UTF-8 al inicio | ok | OK | 100.0 | info: ids_notacion_cientifica | 1.3 |
| 5 | sin encabezado | detenida | sin salida | None | grave: leer_archivo | 0.1 |
| 9 | fila 77388 con un campo de más | error | sin salida | None | grave: leer_archivo | 0.1 |
| 10 | cortado en el byte 38,256,168 de 76,512,334 | error | sin salida | None | grave: leer_archivo | 0.1 |
| 11 | 77,386 filas de 154,772 | ok | OK | 31.37 | — | 5.7 |
| 18 | input/202007.csv.gz | sin corrida | sin salida | None | — | 0.0 |
| 20 | contenido de 202006.csv con nombre 202007.csv | detenida | sin salida | None | grave: leer_archivo | 0.1 |
| 23 | julio sano | en_curso, ok | OK | 100.0 | info: ids_notacion_cientifica; info: ids_notacion_cientifica | 1.7 |
| 24 | sin ctrx_quarter | ok | OK | 95.83 | info: ids_notacion_cientifica; grave: columnas_faltantes; grave: variables_rotas | 1.3 |
| 28 | clase_ternaria sintética (0,6 % BAJA+2, 0,6 % BAJA+1) | ok | OK | 100.0 | info: ids_notacion_cientifica; aviso: columnas_sobrantes | 1.3 |
| 32 | desde la 3.ª columna, los valores corridos un lugar a la derecha (la última se pierde) | ok | OK | 16.34 | info: ids_notacion_cientifica; aviso: variables_rotas; aviso: faltantes_inesperados | 1.1 |
| 33 | mcaja_ahorro <-> mcuenta_corriente | ok | OK | 91.95 | info: ids_notacion_cientifica | 1.2 |
| 34 | mcaja_ahorro con coma decimal entre comillas en 143,791 filas | ok | OK | 93.12 | info: ids_notacion_cientifica; aviso: valores_no_numericos; aviso: faltantes_inesperados | 1.3 |
| 37 | 18,066,128 valores enteros escritos con .0 | ok | OK | 100.0 | info: ids_notacion_cientifica | 1.3 |
| 41 | 5 % de ctrx_quarter y mcaja_ahorro con #N/A, - o #¡VALOR! | ok | OK | 98.78 | info: ids_notacion_cientifica; aviso: valores_no_numericos | 1.3 |
| 43 | 1 % de mcaja_ahorro con Inf o -Inf | ok | OK | 99.9 | info: ids_notacion_cientifica | 1.3 |
| 44 | 73 montos divididos por 1.000 | ok | OK | 33.71 | info: ids_notacion_cientifica | 1.2 |
| 46 | Visa_status + 1 | ok | OK | 93.29 | info: ids_notacion_cientifica | 1.2 |
| 48 | ctrx_quarter vacía en todas las filas | ok | OK | 95.83 | info: ids_notacion_cientifica; grave: variables_rotas | 1.3 |
| 49 | 30 % de vacíos en: ctrx_quarter, mcaja_ahorro, mpasivos_margen, mtarjeta_visa_consumo, mcuentas_saldo, Visa_status, cdescubierto_preacordado, ctarjeta_visa, ctarjeta_visa_transacciones, mcuenta_corriente, mpayroll, Visa_Finiciomora, Master_status, mprestamos_personales, cpayroll_trx, ccaja_ahorro, Visa_mpagospesos, mactivos_margen, mrentabilidad_annual, mrentabilidad | ok | OK | 73.76 | info: ids_notacion_cientifica; aviso: faltantes_inesperados | 1.3 |
| 51 | 15,107 ids en notación científica de 6 cifras | ok | OK | 69.63 | aviso: ids_notacion_cientifica; grave: clientes_repetidos | 7.6 |
| 53 | 500 filas repetidas en posiciones al azar | ok | OK | 100.0 | info: ids_notacion_cientifica; grave: clientes_repetidos | 2.0 |
| 57 | id + 1.000.000.000 en todas las filas | ok | OK | 0.0 | aviso: corte | 8.0 |
| 59 | foto_mes = 202006 | detenida | sin salida | None | grave: leer_archivo | 0.1 |
| 60 | foto_mes = 202007.0 | ok | OK | 100.0 | info: ids_notacion_cientifica | 1.9 |
| 61 | foto_mes = 2020-07 | detenida | sin salida | None | grave: leer_archivo | 0.1 |
| 63 | foto_mes vacío en 7,676 filas | ok | OK | 78.8 | aviso: varios_meses; info: ids_notacion_cientifica | 8.3 |
| 64 | 1,547,720 filas (julio + 9 copias con ids nuevos) | ok | OK | 47.12 | info: ids_notacion_cientifica | 14.5 |
| 66 | julio sano, sin store/referencia/calidad.json | ok | OK | 100.0 | info: ids_notacion_cientifica; grave: referencia_calidad | 1.2 |
| 66b | ctrx_quarter vacía en todas las filas | ok | OK | 91.8 | info: ids_notacion_cientifica; grave: referencia_calidad; aviso: faltantes_inesperados | 1.2 |
