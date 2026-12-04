# Pipeline de bajas: modelos, resultados y pendientes

Dec 2, 2026 · @KSZ · actualizado 4/12/2026

Guía para armar el pipeline con lo que aprendimos en el auto-research (datos 2019) y en los otros hilos. Detalle en la PC: `py\auto_research\RESUMEN_FINAL.md` y `py\auto_research\receta_pipeline.md`.

**Vigente al 4/12: 73 + R1** (las variables rotas se reparan con el valor del mes anterior; decisión de KSZ del 3/12). Desde entonces, 12 pruebas más sobre el 73 (hiperparámetros, forma de entrenar, ensambles, imputación, selección de variables, pesos por mes): ninguna le gana. El modelo está en una meseta. Pendientes de decisión: el corte y el ensamble rodante (sección 9).

## 1. Lo que funciona

- **Undersampling de CONTINUA al 10 %** (experimento de undersampling): misma ganancia y −69 % de tiempo. Está en todos los modelos.
- **Elegir los hiperparámetros con Optuna por ganancia, no por AUC:** la mejora más grande y la única confirmada en todos los meses (+3 a +10 M).
- **BAJA+1 y BAJA+2 juntas como positivas.** Sacar BAJA+1 o tratarla como negativa pierde 9 a 12 M.
- **Ventana de 4 meses** con clase conocida (hasta m−2), móvil cada mes. Con 3 o 6 meses, peor.
- **Deltas relativos (en %)** de los montos contra 1 y 2 meses.
- **400 árboles:** misma ganancia que el 69, más rápido.
- **10 semillas:** desde 10 la ganancia se estabiliza (prueba de semillas).

## 2. Qué tiene cada modelo

**Comunes a los dos:** undersampling (`bagging_freq` 1, `pos_bagging_fraction` = bf, `neg_bagging_fraction` = bf × 0,1) · etiqueta 1 = BAJA+1 o BAJA+2, clase calculada por presencia · ventana de 4 meses hasta m−2 · 10 semillas (100–109), promedio de probabilidades · LightGBM binary, deterministic, force\_col\_wise, max\_bin 255.

|  | **Principal: 73 + R1** | **Sombra: baseline + montos ÷ mediana** |
| --- | --- | --- |
| Script | `iteraciones/073/script.py` + `iteraciones/007/hiperparametros.json` | `baseline_ksz.py` + `hiperparametros_base.json` + `transformar_montos` de `inflacion/a_mediana/script.py` |
| Variables | 602: las 152, lag 1 y 2, delta 1 y 2 relativos ((actual − anterior) / abs(anterior)) de los 73 montos | 760: las 152, lag 1 y 2, delta 1 y 2 absolutos; antes, cada monto ÷ mediana del mes |
| num\_leaves / lr | 122 / 0,0101 | 24 / 0,0140 |
| min\_data\_in\_leaf / feature\_fraction | 138 / 0,463 | 45 / 0,634 |
| bagging\_fraction / neg | 0,732 / 0,0732 | 0,768 / 0,0768 |
| Árboles | 400 | 505 |
| Pesos de clase | BAJA+2 = 2, resto 1 | todos 1 |
| Variables rotas | R1: valor del mes anterior (sección 2.b) | R1, igual (sin medir en 2020; en 2019 la sombra + R1 queda 14 M debajo del vigente) |
| Tiempo por mes (10 semillas, PC de KSZ) | \~5,3 min | \~3,4 min |

Corte de envíos: **pendiente de decisión de KSZ** entre el N fijo de 3.900 y el N óptimo de la última lista medida (el que usó el ensayo, con 5.000 el primer mes). La evidencia favorece el fijo (sección 9).

Referencias del auto-research (2019, julio / septiembre en M): baseline 302 / 252 · iteración 7 308 / 257 · 69 307 / 258. Test septiembre + octubre: 0 268,3 · 7 271,6 · 69 270,6 · 73 270,5.

## 2.b Variables (features) y cómo se calculan en un mes nuevo

El pipeline del ensayo 2020 (`py/ensayo_2020/correr_ensayo.py`) ya calcula todas las variables de un mes nuevo, y lo probó en 9 meses sin errores. Las variables rotas ya se reparan (punto 4, 03/12/2026). Falta controlar las columnas y los tipos del CSV que llega. No se reescribe la lógica: el pipeline importa `armar_variables` de cada modelo.

**Variables de cada modelo**

| | Principal (73) | Sombra (baseline + montos ÷ mediana) |
| --- | --- | --- |
| Función de origen | `armar_variables` de `auto_research/iteraciones/073/script.py` | `transformar_montos` de `auto_research/inflacion/a_mediana/script.py` y después `armar_variables` de `auto_research/baseline_ksz.py` |
| Originales | 152 (todas menos `numero_de_cliente`, `foto_mes` y `clase_ternaria`) | 152, con los 73 montos ya divididos por la mediana del mes |
| Lags | lag 1 y lag 2 de las 152: valor del cliente exactamente 1 y 2 meses antes (304) | igual (304), sobre los valores ya divididos por la mediana |
| Deltas | delta 1 y 2 **relativos**, solo de los 73 montos: (actual − anterior) / \|anterior\|; vacío si el anterior es 0 o falta (146) | delta 1 y 2 **absolutos** de las 152: actual − anterior (304) |
| Total | 602 | 760 |

**Los 73 montos.** Son las columnas que empiezan con `m`, `Visa_m` o `Master_m`. La regla va por prefijo, así que una columna nueva que empiece con `m` entraría sola como monto:
mrentabilidad, mrentabilidad\_annual, mcomisiones, mactivos\_margen, mpasivos\_margen, mcuenta\_corriente\_adicional, mcuenta\_corriente, mcaja\_ahorro, mcaja\_ahorro\_adicional, mcaja\_ahorro\_dolares, mcuentas\_saldo, mautoservicio, mtarjeta\_visa\_consumo, mtarjeta\_master\_consumo, mprestamos\_personales, mprestamos\_prendarios, mprestamos\_hipotecarios, mplazo\_fijo\_dolares, mplazo\_fijo\_pesos, minversion1\_pesos, minversion1\_dolares, minversion2, mpayroll, mpayroll2, mcuenta\_debitos\_automaticos, mtarjeta\_visa\_debitos\_automaticos, mttarjeta\_master\_debitos\_automaticos, mpagodeservicios, mpagomiscuentas, mcajeros\_propios\_descuentos, mtarjeta\_visa\_descuentos, mtarjeta\_master\_descuentos, mcomisiones\_mantenimiento, mcomisiones\_otras, mforex\_buy, mforex\_sell, mtransferencias\_recibidas, mtransferencias\_emitidas, mextraccion\_autoservicio, mcheques\_depositados, mcheques\_emitidos, mcheques\_depositados\_rechazados, mcheques\_emitidos\_rechazados, matm, matm\_other, y 14 de cada tarjeta (Visa\_ y Master\_): mfinanciacion\_limite, msaldototal, msaldopesos, msaldodolares, mconsumospesos, mconsumosdolares, mlimitecompra, madelantopesos, madelantodolares, mpagado, mpagospesos, mpagosdolares, mconsumototal, mpagominimo.

**División por la mediana (solo la sombra).** Cada monto se divide por la mediana de esa variable en su propio mes, calculada con todos los clientes de ese mes. Si la mediana es 0, se usa la mediana de |x| de los valores distintos de 0; si tampoco hay, se divide por 1. Se aplica a cada mes por separado (el nuevo, los de train y los de historia) antes de armar lags y deltas. No usa la clase, así que el mes nuevo puede calcular su propia mediana sin fuga.

**Qué hace falta cuando llega `input/<yyyymm>.csv`**

1. **Historia: 8 meses, de m−7 a m.** Para predecir m se necesitan m−1 y m−2 (lag 2 y delta 2). El train es m−5..m−2, y cada uno necesita sus 2 meses previos, así que se llega hasta m−7. La clase de m−2 se calcula por presencia en m−1 y m, así que también hace falta el mes nuevo. El pipeline guarda cada archivo en `historia/<mes>.parquet` y arranca con 201901–201912 copiados.
2. **Lectura de `numero_de_cliente`.** Se lee el CSV con pandas (como número decimal si aparece algún `4.8e+07`). Se controla que no haya vacíos ni decimales y se pasa a int64. Cada archivo se procesa una sola vez (`procesados.txt`).
3. **Clientes nuevos sin historia.** No se imputa nada. Si el cliente no estaba en m−1 o m−2, sus lags quedan vacíos y sus deltas también. LightGBM manda los vacíos a su propia rama. Si estaba en m−2 pero no en m−1, el lag 2 tiene valor y el lag 1 queda vacío.
4. **Variables rotas (resuelto el 03/12/2026, `ensayo_2020/rotas.py`).** Detector de perfil: una variable está rota en m si el % de clientes con valor distinto de 0 cae a menos del 2 % de su nivel normal (mediana de los últimos 6 meses sanos anteriores a m) y ese nivel equivale a ≥ 1.000 clientes. Calibrado solo con 2019; no confunde los picos de cierre de trimestre (`Visa_delinquency`) ni los cambios permanentes (`pagodeservicios` en 201906). **Reparación R1:** cada rota toma el valor del mismo cliente en el mes anterior (encadenado hasta 4 meses; sin mes anterior, vacío), en memoria y **antes** de armar lags, deltas y la división por la mediana, así que m+1 y m+2 también leen el valor reparado. Se aplica a los dos modelos. El reporte lista las rotas del mes (`variables_rotas`) y todo lo reparado (`variables_reparadas`, mes:variable). Con `--rotas ninguna` se reproduce el ensayo congelado.

**Qué falta en el script para producción**

- [x] Variables rotas: se reparan con el mes anterior (R1), también en los lags de los meses siguientes (03/12/2026, decisión de KSZ). La sombra con R1 no está medida.
- [ ] Controlar el CSV antes de procesar: mismas columnas que la historia (si falta una, hoy falla con error de columna; si sobra una, se rompe al armar los lags), tipos numéricos y separador.
- [ ] Revisar la regla de los montos por prefijo contra las columnas del archivo real de la cátedra.
- [ ] Sacar las rutas fijas (`C:/Users/keila/datos/ensayo_2020`) y la importación desde `auto_research/` para que corra en una VM.

## 3. Tiempos (límite 15 min por mes)

Medido en la PC de KSZ (15 GB de RAM, 12 núcleos), no en una VM: **8,7 a 9,0 min por mes** con los dos modelos y 10 semillas. La cátedra supone una VM; ahí puede ser más rápido o más lento.

**Si un mes no llega a tiempo:** predecir con el modelo del mes anterior, guardado en disco (casi sin costo de tiempo; pierde lo que haya cambiado en un mes). La sombra y las 10 semillas se mantienen.

## 4. Qué tiene que mostrar el reporte mensual

- Curva de ganancia de cada modelo y el N elegido.
- Cuántos clientes tienen probabilidad alta, para ver si el mes viene distinto.
- Comparación principal contra sombra: ganancia, AUC y cuántos clientes comparten en la lista.
- Variables rotas detectadas ese mes.

## 5. Reglas fijadas de antemano

- **Variables rotas** (cambiada el 03/12/2026 por KSZ): detectarlas con el perfil de cada variable y repararlas con el valor del mismo cliente en el mes anterior (R1), en los dos modelos, y avisarlo en el reporte. Antes decía "pasarla a vacío", pero vacío perdió −4,1 M en 202006–09. R1 dio "mantenido" con la regla de 2019 (+2,1 M, gana los tres meses; `auto_research/rotas_r1/decisiones.md`) y +3,6 M en 202006–09 (exploratorio, `exploratorio_2020/CONCLUSIONES.md`). Octubre 2019 no se usó.
- **Si falla el modelo principal:** la recomendación sale de la sombra; si fallan los dos, del modelo guardado del mes anterior.
- **Meses con pocas BAJA+2** (febrero 2020: 213): no cambiar el corte por un solo mes raro; anotarlo.
- El modelo no se cambia durante la corrida de 2020: se definió con 2019.

## 6. Reproducibilidad

Python 3.14.7 · LightGBM 4.7.0 · pandas 3.0.6 · pyarrow 25.0.1 · numpy 2.5.3. Datos: `competencia_02_crudo.csv` → `preparar_datos_arreglo.py` → `datos/<mes>.parquet`; copias en `C:/Users/keila/datos/`. Ensayo: `py/ensayo_2020/correr_ensayo.py`.

## 7. Probado fuera del auto-research

- **Undersampling:** r = 10 %, −69 % de tiempo sin perder ganancia (incorporado).
- **Semillas:** la ganancia se estabiliza desde 10 (gráficos en `auto_research/semillas/resultados`).
- **Análisis de errores:** \~1/3 de las bajas no son predecibles con los datos del mes: se "apagan" recién en m+1. Fuga de plata, gemelos y segmentar no las recuperan.
- **Especialista para activos estables:** AUC 0,836 contra 0,847 del general. Peor.
- **Ensayo 2020:** 202006 llegó con 47 variables rotas; el AUC bajó de 0,94 a 0,90–0,91 los meses siguientes. Apareció el bug de `numero_de_cliente` en notación científica.

## 8. Todo lo probado o descartado

Todo lo que se probó o se descartó, con su resultado y la decisión. Δ = ganancia contra el modelo vigente de ese momento (69 o 73; desde el 3/12, 73 + R1). Regla: un mes de validación al principio (agosto 2019), después julio + septiembre y desde el 2/12 julio + agosto + septiembre (margen 1,9 M). Octubre 2019 no se usó para elegir.

| Idea | Resultado | Decisión |
| --- | --- | --- |
| **Lo que forma el modelo** | | |
| Hiperparámetros elegidos por ganancia en vez de AUC (it. 7) | +5,3 M (agosto) | En el modelo |
| Deltas relativos de los montos (it. 21) | +6,0 M | En el modelo |
| Solo deltas relativos de montos, sin los absolutos del resto (it. 49) | +3,1 M | En el modelo |
| Peso 2 a BAJA+2 (it. 69) | +3,7 M | En el modelo |
| 400 árboles (it. 73, el 69 rápido) | Igual que el 69, más rápido | En el modelo |
| Undersampling de CONTINUA r = 0,1 | Misma ganancia, −69 % de tiempo | En el modelo |
| 10 semillas | La ganancia se estabiliza desde 10 | En el modelo |
| Ventana de 4 meses (contra 3 y 6) | 3 y 6 meses, peor | En el modelo |
| Variables rotas → mes anterior (R1) | Mantenido: +2,1 M (2019, gana los 3 meses); +3,6 M en 202006–09 | En el pipeline (3/12) |
| **Etiquetas y pesos** | | |
| Solo BAJA+2 positiva / BAJA+1 como negativa | −9,5 / −12,4 M | Descartado |
| BAJA+1 con peso 0,5 | Empate | No entra |
| BAJA+1 blanda 0,5 / 0,3; BAJA+1 con peso 0,3 | −2,3 / −3,5 M; −1,75 M | Descartado / empate hacia abajo |
| BAJA+3 positiva (peso 1 / 0,5) | +0,9 / +1,8 M | Empate |
| Pesos por Optuna (BAJA+1, BAJA+3); sin BAJA+1 | +2,1 / +1,0 M; −6,9 M | Empate; descartado |
| Modelo solo con bajas (BAJA+2 vs BAJA+1) combinado con el 73 | Gana a = 0 (el 73 solo) en junio | Frenado por regla; etapa 2 sin correr |
| Meses recientes con más peso (× 0,8) | −2,3 M | Descartado |
| **Variables** | | |
| Lag 3 de todas | +0,3 M (3 meses) | Empate |
| Histórico del grupo: relativo por el mayor / mín, máx y promedio de 3 meses | +0,4 / +0,7 M | Empate |
| Desvío contra su propia historia (z-score, 8 variables) | −1,6 M | Empate |
| Clusters: prototipos de bajas, trayectorias (4 variantes) | +1,1 a −0,8 M | Empate |
| Sueldo como variable (cobra sí/no) | −0,15 M | Empate |
| Visa + Master sumadas | Empate | No entra |
| Variables del 95 % de la importancia (≈ 230 de 602) | −2,3 M (entrena en la mitad de tiempo) | Descartado; palanca si falta tiempo |
| Inflación 2019: ÷ mediana / percentil / IPC | −1,8 / −6,6 / −2,6 M | Empate / descartado / descartado |
| Inflación 2020 sobre 73 + R1: ÷ mediana / percentil / IPC (exploratorio, 202004–09) | −4,0 / −9,7 / −2,4 M por mes | Descartado |
| **Variables rotas** | | |
| Rotas → vacío (it. 72) | Empate en 2019; −4,1 M en 202006–09 | Reemplazado por R1 |
| Indicador 0/1 de variable reparada (R2) | −1,7 M (2019); −0,8 M (2020) | Empate |
| Mediana para clientes sin mes anterior (R3) | −0,8 M contra R1 (2020) | Empate |
| Ridge en vez de R1 | −2,0 M | Descartado |
| Rotura inducida de 2 variables, 1 a 4 meses (2019) | Pierde menos que el ruido | No mide el encadenado |
| **Modelo y segmentación** | | |
| Dos modelos por sueldo (cobra / no cobra) | −3,0 M | Descartado |
| Especialista para activos estables | AUC 0,836 contra 0,847 | Descartado |
| Fuga de plata, gemelos, segmentar (análisis de errores) | No recuperan las bajas que se apagan en m+1 | Descartado |
| Sacar clientes nuevos | −0,9 M | Descartado |
| Lambdarank (it. 60) | −4,3 M | Descartado |
| Combinado (todos los empates juntos, re-optimizado) | −0,1 M | Empate |
| **Hiperparámetros del 73** | | |
| max_depth 10 / 14 | −1,6 / −1,0 M | Empate; no se re-busca |
| Bagging de las bajas: pos 1 / + CONTINUA peso 10 | +0,2 / −0,6 M | Empate |
| Optuna de forma (md 16, 113 hojas, min_data 64, 500 árboles) | −0,95 M | Empate |
| path_smooth 50 / bynode 0,5 / max_bin 63 | −0,6 / −1,6 / −1,1 M | Empate |
| extra_trees (400 / 800 árboles) | −10,2 / −7,0 M | Descartado |
| **Ensambles** | | |
| 69 + 73 | Empate (casi el mismo modelo) | No entra |
| 73 + R1 con la sombra (50/50 rangos) | −6,3 M (la sombra sola, −14 M) | Descartado |
| Ensamble rodante (vigente + modelo del mes anterior) | +0,2 M | Empate: candidato, decide KSZ |
| Más semillas (más de 10) | Empate | No entra |
| **Corte de envíos** | | |
| Corte adaptativo con probabilidad calibrada | −3,0 M | Descartado |
| Corte por umbral sin calibrar | −0,6 M | Empate |
| N óptimo del último mes contra N fijo 3.900 (sept. 2019) | 251–252 M contra 256 M | Pendiente: decide KSZ |
| Cortes 2020 (exploratorio, 202003–09): último óptimo / suavizado / probabilidad contra fijo 3.900 | −5,5 / −2,8 / −14,7 % (principal) | Gana el fijo; decide KSZ |
| **Descartado sin correr** | | |
| Recorte de CONTINUA, ranking y Random Forest | Otros grupos: −8,1 M (recorte 20 %), −10,5 M (lambdarank), −2,4 M (RF en ensamble) | No se corrió |
| miceforest, multiclase, indicadores de faltante con lags | Otros grupos: −5,2 M, −5,8 a −7,5 M, −4 M | No se corrió |
| XGBoost / CatBoost en ensamble | No instalados | En pausa |
| "Estilo ganador" (BAJA+2 vs CONTINUA reordenando el top) | — | Anotado, sin correr |

**Lección:** con un solo mes de validación no se distinguen mejoras de 2 a 6 M (ruido \~3,3 M). Hay que juzgar con varios meses.

**Negocio:** el 20 % de los clientes, los "dormidos" (poca plata, poco sueldo, tarjeta sin uso), concentra \~75 % de las bajas.

## 9. Para revisar

- **Tiempo:** medir el 73 + la sombra con 10 semillas en la PC y en una VM. Hoy 9 min en la PC.
- ~~**Variables rotas:** 202006 trajo 47. Revisar que el detector las marque y qué se hace (vacío o mes anterior).~~ Resuelto el 03/12: detector de perfil + R1 (sección 2.b). Pendiente: medir la sombra con R1.
- **Cómo vienen los números:** IDs en notación científica, separador, encabezado y tipos de cada `input/<yyyymm>.csv` antes de procesar.
- **El corte (decide KSZ):** N fijo de 3.900 o N óptimo del último mes medido. En septiembre 2019 el N óptimo copiado salió peor (251–252 M contra 256 M del fijo). En 2020 (exploratorio, 202003–09, `exploratorio_2020/CONCLUSIONES.md`) ganó el fijo en principal y sombra: el último óptimo pierde −5,5 % / −4,3 %, el suavizado (mediana de 3 óptimos) −2,8 % / −2,6 % y el corte por probabilidad −15 % / −17 %. Hay que decidir antes de la clase.
- **Ensamble rodante (decide KSZ):** predicción = 0,5 × rango del modelo de este mes + 0,5 × rango del modelo del mes anterior. Empate en 2019 (+0,16 M; corte 3.900 +1,8 M), costo de tiempo ~0, y deja guardado el respaldo para un mes que no llegue a tiempo. En contra: no suma por la regla y agrega una pieza que puede fallar. Sin confirmar en octubre. Datos en `auto_research/tanda_seis/decisiones.md`.
- **La sombra:** en 202006 perdió 33 M contra la principal (dividir por la mediana falla con columnas en cero; ahora se repara con R1, sin medir en 2020). En 2019, la sombra + R1 queda 14 M debajo del vigente.
- Para mirar en 2020: la tendencia del score de cada cliente. (Los cortes suavizado y con piso y techo ya se midieron en 2020: pierden contra el fijo; sección 8.)
- **En pausa:** las ideas de los grupos contra el baseline y el ensamble con XGBoost o CatBoost.
- **Inflación en 2020 (exploratorio):** ajustar los montos por mediana, percentil o IPC sobre el 73 + R1 en 202004–09: las tres pierden (−4,0, −9,7 y −2,4 M). No cambia el pipeline.
- **Octubre 2019** sigue reservado para medir el modelo final una sola vez.

## 10. Para probar (ideas de otros grupos)

Hipótesis para probar contra el 73 con la regla de siempre (julio + agosto + septiembre), una por vez y cuando haya uso disponible. Ninguna está confirmada: los números de los otros grupos salen de un solo mes, con un ruido de ±4,6 M. Además, en sus auto-research lo que subió agosto (+4,5 % en promedio) quedó en +0,3 % en octubre.

| Idea | Qué encontraron los otros grupos | ¿Lo probamos? | Prioridad | Por qué |
| --- | --- | --- | --- | --- |
| Reparar rotas con el valor del mismo cliente en el mes anterior, incluidos los saltos de cierre de trimestre en Visa y Master `mpagado` y `delinquency` | Flor guiado: +1,38 M (rentabilidad, comisiones y márgenes en cero), +1,87 M (Visa en marzo y junio) y +2,23 M (Master), en agosto. Grupo de missings, forward fill: +1,3 M (EXP1) y +1,9 M (EXP2) en octubre, no significativos. | Sí (03/12): mes anterior **mantenido** con la regla de 2019 (+2,1 M) y +3,6 M en 202006–09; vacío −4,1 M en 2020. **Incorporado al pipeline.** Los saltos de trimestre de Visa/Master, no probados. | Hecha | Lo encontraron dos grupos por separado, cuesta segundos y ataca lo de 202006 (47 rotas). Los cierres de trimestre se repiten en 2020. |
| Imputar solo las rotas del mes con un regresor (Ridge) ajustado en la ventana de 4 meses | Grupo de missings, Ridge sobre todas las variables: +5,17 M en EXP2 (p Holm 0,0001), pero +1,76 M no significativo en EXP1. Un solo mes de test. | Sí (4/12): Ridge en vez de R1, −1,96 M, descartado. | Hecha | Reconstruye un valor distinto por cliente donde el mes anterior también está roto o no hay historia. Acotado a las rotas, el costo de tiempo es bajo. Probar después de la anterior y compararlas. |
| Ensamble principal + sombra (promedio de rangos) | Flor guiado: modelo vigente + uno igual con montos como percentil, 50/50 de rangos: +3,94 M. Ema abierto: promedio de 5 modelos distintos: +1,02 M. | 69 + 73: empate (eran casi el mismo modelo). 73 + R1 + sombra (4/12): −6,25 M, descartado. | Hecha | No suma tiempo, porque los dos ya corren. Un ensamble suma cuando los modelos son distintos, y la sombra lo es. Necesita resolver antes las rotas: en 202006 la sombra perdió 33 M. |
| Bajar el peso de BAJA+1 a 0,3 (sin sacarla) | Ema abierto: +8,06 M, el salto más grande de todos. Ema guiado: BAJA+2 con peso 3, +3,12 M. Los tres modelos que le ganaron al baseline en octubre entrenan con BAJA+1 pesando menos que BAJA+2. | BAJA+1 a 0,5: empate. Solo BAJA+2: −9,5 M. Peso 0,3 (3/12): −1,75 M, empate hacia abajo; blandas 0,5 / 0,3 descartadas. | Hecha | No cuesta tiempo. Pero con 0,5 ya empatamos, así que hay que esperar poco. |
| Quedarse con las variables que suman el 95 % de la importancia | Flor abierto: +2,36 M (327 variables). Ema guiado: 242 recortes, ninguno pasó. | Sí (4/12): −2,30 M, descartado; entrena en la mitad de tiempo. | Hecha | Aunque empate, baja el tiempo por mes, y eso da margen para los 15 minutos. |
| Contar cuántas veces subió cada variable contra 1 y 2 meses atrás, y el coeficiente de variación de 3 meses | Ema guiado: +2,68 M y +2,76 M en agosto, pero esa corrida fue la que peor pasó a octubre (+7,3 % → +0,6 %). | Resúmenes de 3 meses y desvío contra su historia: empate. El conteo, no. | Baja | Es parecido a lo que ya empató. |
| Monto como percentil dentro del mes, agregado sin sacar el nominal | Caro guiado: +0,37 M. Reemplazar el monto empeoró en las 4 corridas que lo hicieron. | Solo como reemplazo: −6,6 M. | Baja | Ganancia chica. Se aprovecha mejor dentro del ensamble con la sombra. |
| Otras imputaciones de todas las variables: forward fill + mediana, ceros, media, mediana o moda | Grupo de missings: forward fill + mediana posterior dio la mejor AUC (+2,4 M en EXP1), pero ninguna le ganó a forward fill solo con Holm. | Rotas → vacío: empate (2019), −4,1 M (2020). Mes anterior (R1): en el pipeline. Ridge: descartado. | Hecha | LightGBM ya maneja los vacíos. Tapar todos los vacíos borra señales como "no tiene el producto". |
| Marcar faltantes: un indicador 0/1 de "este dato vino vacío o fue imputado". Con y sin indicadores (EXP1 contra EXP2 del grupo de missings) | EXP2 agregó 150 indicadores más sus lags y deltas (1.050 columnas): su E0 dio 286,1 M contra 290,1 M del E0 sin indicadores (EXP1), o sea 4 M menos. Comparación solo descriptiva, porque cambian también hiperparámetros, árboles y N. Forward fill + indicadores (sin lags) en EXP1: 291,2 M contra 291,3 M de forward fill solo, sin aporte. | Indicador por variable reparada (R2, 4/12): −1,73 M, empate; en 2020, −0,8 M. | Hecha | Todos los indicadores, no: LightGBM ya separa los vacíos en su propia rama, así que el indicador repite información y suma columnas y tiempo. Sí tiene sentido un solo indicador por variable rota cuando la imputamos (ideas 1 y 2), porque ahí el modelo deja de ver que el dato era vacío. Probarlo junto con la idea 1, con y sin el indicador. |
| Sumar 201901–02 o ponderar los meses recientes | Caro: +3,17 M. En otras 3 o 4 corridas fue negativo (hasta −4,67 M). | Ventanas de 3 y 6 meses: peor. Meses recientes × 0,8 (4/12): −2,27 M, descartado. | Hecha | Resultado inconsistente entre grupos, y con la ventana móvil de 2020 no aplica igual. |
| Poner en nulo los meses previos a un cambio de definición (pago de servicios y pagomiscuentas en 201906, transferencias, mobile app) | Flor guiado: +2,00 M, pero −1,51 M y −0,53 M en las otras variantes. | No. | Baja | En 2020 la ventana de 4 meses ya no incluye meses anteriores a 201906. |
| miceforest, indicadores de faltante con lags, multiclase, lambdarank, más semillas, RandomForest o extra trees en el ensamble | Todos empeoraron: miceforest −5,2 M; multiclase −5,8 a −7,5 M; lambdarank −10,5 M; más semillas, siempre negativo. | Más semillas: empate. | Descartar | Fallaron en varios grupos. miceforest además queda descartado por tiempo: no entra en los 15 min por mes. |

El submuestreo fijo de CONTINUA les salió mal (20 %: −8,09 M; proporción 5:1: −33,68 M). Eso no contradice nuestro r = 10 %, que se sortea por árbol y se validó con 15 valores. Fuentes: [repo del grupo de missings](https://github.com/AgustinBerna/experimentos-colaborativos/tree/main/consolidado) y el PDF "resumen experimentos" con los auto-research de Flor, Ema y Caro.
