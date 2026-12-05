# Comparación: pipeline de Jaqui (pipeline_c2) contra el nuestro (73 + R1 + sombra)

Fecha: 04/12/2026. Fuentes: repo `JaquelineGirabel/dmeyf2026_original`, rama `feature/pipeline`, carpeta
`pipeline_c2` (README, `strategies/*/params.json`, código), `strategies.txt` y capturas del dashboard que pasó
Jaqui; de nuestro lado `MODELO_VIGENTE.md` y `HISTORIAL.md`. Solo lectura: no se corrió nada.

## 0. Advertencia sobre los números

Ninguna ganancia de un lado se puede comparar directo con una del otro todavía:

- Jaqui mide su test en **201910** (287 M de media, 20 semillas, intento 54, entrenado con 201901–201908, corte
  3,1 %). Nosotros **no miramos octubre** (reservado), y nuestro "test final" del 30/11 fue la media de
  201909 + 201910 con 4 meses de train (73: 270,5 M). Distinto mes, distinto train, distinto corte: **no comparable**.
- Sus 9,2 min por mes son en una Mac M3 (8 núcleos) con **2 semillas** del intento 54; nuestros ~9 min son en tu PC
  (12 núcleos) con **10 semillas**. Distinta máquina y distinta cantidad de semillas.
- La forma limpia de comparar: los dos pipelines sobre los **mismos meses de 2020** (por ejemplo 202001–202004,
  que ya tienen clase), con la misma fórmula de ganancia (+1.072.500 por BAJA+2, −27.500 por envío). Ella ya
  tiene sus `churn_2020xx.csv`; nosotros tenemos las listas del ensayo. Es barato: no hay que entrenar nada,
  solo cruzar archivos con la clase.

## 1. Tabla de diferencias, decisión por decisión

| Decisión | Jaqui | Nosotros | Qué dice nuestra evidencia | Quién está mejor |
|---|---|---|---|---|
| **Variables** | 152 originales + lag 1, 2 + delta 1, 2 de **todas** = 760 | 152 + lag 1, 2 de todas + delta 1, 2 **relativos** solo de los 73 montos = 602 | It. 21 (deltas relativos de montos) +6,0 M; it. 49 (solo esos deltas) +3,1 M, ambas mantenidas | Nosotros (probado) |
| **Variables rotas** | Rota = un solo valor para todos los clientes (si en 2019 tenía varios). Se repara con el valor del mes anterior (ya reparado, encadena sin límite) | R1: rota = cae a < 2 % de su nivel normal (detecta también roturas parciales). Mes anterior, hasta 4 meses | R1 +2,1 M en 2019 (gana los 3 meses), +3,6 M en 2020; vaciar −4,1 M | Muy parecidas. La nuestra detecta más casos; la de ella avisa en el dashboard si la rota es de las 20 más importantes (buena idea) |
| **Inflación** | Montos a percentil del mes (positivos 0..1, negativos 0..−1, cero queda cero) y los deltas se calculan sobre el percentil | Montos nominales (la sombra usa ÷ mediana) | Percentil: −6,6 M en 2019 (sobre el 69) y −9,7 M por mes en 2020 (sobre 73 + R1) | Nosotros. Ojo: nuestro percentil no era idéntico al suyo (ella separa signos y deja el cero), así que no es prueba exacta de su versión |
| **Target** | Positivas = BAJA+1 y BAJA+2, mismo peso | Positivas = BAJA+1 y BAJA+2, **peso 2 a BAJA+2** | Peso 2: it. 69, +3,7 M. (Lo que perdió fue *bajar* el peso de BAJA+1: blanda 0,5 / 0,3, peso 0,3; no el usar BAJA+1) | Igual base; nosotros un paso más |
| **Undersampling** | Por árbol, r = 0,1 (pos = bagging, neg = bagging × 0,1) | Idéntico | Es el resultado del experimento colaborativo de ustedes dos | Igual |
| **Hiperparámetros** | Optuna 100 intentos, **por AUC**, train 201901–08, valida 201909. Usa el intento 99 (el más rápido a < 0,003 AUC del mejor): 219 hojas, lr 0,018, min_data_in_leaf 29, 482 árboles | Elegidos **por ganancia** (it. 7): 122 hojas, lr 0,0101, min_data_in_leaf 138, 400 árboles | Elegir por ganancia en vez de AUC: +5,3 M (it. 7) y es lo único que se sostuvo en el test final (+3,3 M meseta, +9,8 M corte ciego) | Nosotros. Ojo: su AUC alto no garantiza ganancia; la ganancia depende de los primeros ~4.000 de la lista, el AUC mira toda la lista |
| **Validación** | Un solo mes (201909) para modelo y corte; S3 (sin entrenar aún) usa 4 meses 201906–09 | Tres meses (jul/ago/sep), 10 semillas pareadas, regla fijada antes, octubre reservado | El 30/11 vimos que decidir con un mes engaña (maldición del ganador) | Nosotros. Su S3 va en nuestra dirección |
| **Ventana de train** | 10 meses móviles (M−11 a M−2) | 4 meses móviles | En 2019: 3 y 6 meses peores que 4. **10 meses no lo probamos** (en 2019 no hay 10 meses antes de julio) | No se puede decidir con 2019. Sí se puede mirar en 2020 (exploratorio) |
| **Corte** | % de clientes: 3,1 % (elegido en 201909 con el intento 54, se recalcula con el 99) | Hoy 5.000 el 1.er mes y luego N óptimo; recomendado **fijo 3.900** (pendiente tu OK) | Fijo 3.900 ganó en 2020 (+5,5 % contra el N óptimo); proporcional a bajas esperadas −20 M en 2020 | Parecido: con ~130 mil clientes por mes en 2019 (1,56 M de filas en 12 meses), 3,1 % ≈ 4.050 envíos, muy cerca de nuestros 3.900; un % casi equivale a un N fijo. El nuestro está mejor probado |
| **Semillas** | Las que entren en el reloj (≈ 5 con el intento 99; corrió con 2) | 10 fijas | La ganancia se estabiliza desde 10 semillas | Nosotros. Con 2–5 semillas su lista tiene más ruido |
| **Estrategias** | S1 reentrena cada mes; S2 = modelo de 2019 sin reentrenar nunca; S3 = S1 con modelo y corte elegidos en 4 meses | Principal (73 + R1) + sombra (baseline + ÷ mediana) | — | Ella mejor diseñada como *control*: S2 responde "¿sirve reentrenar?", que nosotros no medimos |
| **Respaldo (fallback)** | S2 escribe la salida si la elegida falla o no le alcanza el tiempo; controla el reloj antes de cada semilla (corta si quedarían < 2 min) | Plan B escrito: modelo guardado del mes anterior (pierde ~1,9 M). No hay control de reloj por semilla | — | Ella (está implementado y automatizado) |
| **Validación del archivo** | Nombre, mes repetido, meses posteriores, faltan M−1/M−2, filas de otro mes, clientes repetidos, columnas faltantes o de más, no numéricos, faltantes raros, PSI > 0,25, alertas Passed/Warning/Critical | Lo básico del ensayo; bug conocido del `numero_de_cliente` en notación científica | — | Ella, claramente |
| **Reporte / dashboard** | Dashboard con 6 pestañas (ejecución, calidad, estrategias, resultados, modelo, metodología), ganancia real a M−2, backtest 201911–12 | Pendiente (plan: reporte acumulativo con métricas estándar y alarma de suma de probabilidades) | — | Ella, claramente |
| **Reanudar si se corta** | Cada paso guarda lo que produce; relanzar sigue donde quedó | No | — | Ella |
| **Tiempo** | 9,2 min (Mac, 2 semillas, 10 meses, intento 54). `train` offline 7,2 h + ≈ 11 h de S3 | ~9 min (tu PC, 10 semillas, 4 meses) | — | No comparable (ver sección 0); por árbol y por mes de datos el nuestro es mucho más liviano |

## 2. Resumen honesto

- **Modelo (lo que decide la ganancia):** casi todo lo que la separa de nosotros ya lo probamos y perdió o
  no se probó con ganancia: percentil (−6,6 / −9,7 M), hiperparámetros por AUC (el cambio a ganancia dio +5,3 M),
  sin peso a BAJA+2 (−3,7 M), deltas de todas las variables en vez de relativos de montos, pocas semillas,
  validar con un solo mes. Es esperable que **nuestro modelo gane**, pero no está medido mano a mano (sección 0).
- **Ingeniería (lo que piden "medición" e "industrialización" en la consigna):** ella está muy por delante:
  validación del archivo, alertas, S2 como respaldo y control, reloj por semilla, reanudación, dashboard,
  backtest para tener ganancia real desde el primer mes.
- **Lo que ninguno sabe:** si 10 meses de ventana es mejor o peor que 4 en 2020.

## 3. Recomendación para el pipeline grupal

> Actualizado con la sección 6 (04/12) y la **sección 7** (05/12): la recomendación vigente está al final de la
> sección 7 (principal = modelo 4m).

Usar **su arquitectura** (orquestador, chequeos, dashboard, S2, reloj, reanudación) y **nuestra receta de modelo**
como la "elegida". Concretamente, en orden:

1. **Comparar en los mismos meses** (sección 0): ganancia real de su S1 y de nuestro 73 + R1 en 202001–202004.
   Sin entrenar nada. Esto convierte "es esperable" en evidencia, y es lo que convence a la compañera.
2. Si gana el 73 + R1: agregarlo como estrategia en su repo (su README tiene la sección "Cómo agregar una
   estrategia"). Receta: nuestras variables, R1, hiperparámetros del 73, peso 2 a BAJA+2, 4 meses, 10 semillas,
   corte fijo 3.900.
3. **Quedarse con su S2** (modelo de 2019 sin reentrenar) como respaldo y como control "¿sirve reentrenar?".
   Nuestra sombra puede quedar como cuarta estrategia de comparación o salir, según tiempo.
4. Llevar a su dashboard nuestras métricas estándar (% de la ganancia máxima, recall y precisión en la lista,
   AUC, BAJA+2 del mes) y la alarma de suma de probabilidades (saltó ×2,6 en 202006).
5. Ventana 4 contra 10: probarla en 2020 como exploratorio, porque con 2019 no se puede.

## 4. Preguntas para que decidas vos

- ¿Quién trae la receta del modelo al pipeline grupal: la nuestra entera, o se negocia variable por variable?
- ¿Hacemos la comparación del punto 1 antes de hablar con Jaqui (te da argumentos con números)?
- ¿S2 de ella reemplaza nuestro "modelo del mes anterior" como respaldo? (S2 tarda segundos y no depende de que
  el mes anterior haya salido bien.)

## 5. Cosas a verificar en su código (no corridas)

- Lee `numero_de_cliente` con `TRY_CAST(... AS BIGINT)` y **descarta en silencio** las filas donde falla. Si
  llega en notación científica (el bug que encontramos en 2020), hay que ver si se pierde el cliente o se
  redondea el número.
- `min_data_in_leaf` 29 fue elegido con 8 meses de train; en producción entrena con 10 meses (≈ 1,3 M de filas).
  Ella lo discute en su README; es razonable pero no está medido.
- Sus 9,2 min son con 2 semillas del modelo lento; con el intento 99 y ≈ 5 semillas no está medido todavía.

## 6. Resultado: ganancia real en 202001–202004, mismos meses y misma clase (04/12, exploratorio)

Pedido por KSZ ("a ver, dale"). Nada se entrenó: se cruzaron listas ya hechas con la clase real.

- **Nuestro:** listas del ensayo 2020 (`datos/ensayo_2020/pipeline/listas/principal_2020xx.csv`), 73 con 10
  semillas y ventana de 4 meses, **sin R1** (el ensayo es anterior a R1), clase de `oraculo/`.
- **Jaqui:** no subió sus `churn_*.csv` al repo, pero su base `store/pipeline.sqlite` (en GitHub) guarda la
  ganancia real que midió su propio pipeline (`real_metrics`) y la curva de ganancia cada 0,1 % de clientes
  (`profit_curves`). Su S1 es el **intento 54 con 2 semillas** (no el 99 que piensa usar), ventana de 10 meses.
- Control: los BAJA+2 de cada mes y la cantidad de clientes coinciden en las dos fuentes (521 / 213 / 398 / 524).
- Su ganancia a 3.900 envíos sale de interpolar su curva entre dos puntos de la grilla (≈ 145 clientes de
  separación): error de ± 1 BAJA+2, o sea ± 1 M.

| Mes | Nuestro, corte propio | Jaqui S1, corte propio (3,1 %) | Nuestro a 3.900 | Jaqui S1 a 3.900 | Diferencia a 3.900 | Máximo de la curva nuestro / Jaqui |
|---|---|---|---|---|---|---|
| 202001 | 253,0 (5.000) | 262,0 (4.431) | 261,3 | 270,4 | −9,1 | 264,7 / 273,5 |
| 202002 | 8,8 (5.000) | 21,7 (4.532) | 28,1 | 36,1 | −8,1 | 59,6 / 66,2 |
| 202003 | 165,7 (3.575) | 161,8 (4.598) | 162,3 | 167,5 | −5,3 | 169,5 / 173,2 |
| 202004 | 132,8 (1.812) | 186,6 (4.614) | 184,3 | 182,9 | +1,3 | 182,7 / 190,9 |
| **Total** | **560,3** | **632,1** | **635,8** | **657,0** | **−21,2 (−5,3 por mes)** | 676,5 / 703,7 |

(Millones de pesos. "Máximo de la curva" = la mejor ganancia posible con ese ranking eligiendo el corte en la
misma grilla del 0,1 %: mide el ranking sin depender del corte.)

**Lectura:**
1. **Con el corte propio de cada uno, ella gana por 72 M**, pero casi todo es el corte: nuestro N óptimo
   heredado envió 1.812 en 202004 (−51 M contra 3.900) y 5.000 en 202002. Con el fijo 3.900 esa diferencia
   desaparece (otra evidencia a favor del fijo).
2. **Con el mismo corte (3.900), su modelo gana 3 de 4 meses, −5,3 M por mes de media.** El máximo de la curva
   también es mayor en los 4 meses (+3,7 a +8,2 M). Es decir: en estos meses su ranking fue mejor que el nuestro.
   Es una sorpresa respecto de lo que esperábamos en la sección 2.
3. Su S2 (modelo 2019 sin reentrenar) a 3.900: 631,7, casi igual a nuestro 635,8. Lo que la pone arriba es su
   S1 reentrenado, no la receta "en sí" congelada.
4. **Qué no se puede concluir:** cuál de sus diferencias produce la ventaja (ventana de 10 meses, percentil,
   hiperparámetros, variables). Lo más sospechoso es **la ventana de 10 meses**, que es lo único que nunca
   probamos (el percentil ya lo probamos en 2020 sobre nuestro modelo y perdió 9,7 M).
5. **Límites:** 4 meses, uno de ellos atípico (202002, 213 BAJA+2); nuestro lado sin R1 (en 202002 había
   6 variables rotas, R1 podría haber ayudado); su lado con 2 semillas del intento 54 (con el 99 puede cambiar);
   2020 no se usa para elegir el modelo según la consigna. Es exploratorio, pero la señal va en contra de
   nuestra expectativa y merece una prueba limpia en 2019.

**Recomendación:** antes de decidir qué receta lleva el pipeline grupal, probar **ventana de 10 meses contra 4**
con el juez de 2019 en la medida en que se pueda (en septiembre 2019 hay como máximo 7 meses de train:
201901–201907), y como exploratorio en 2020 con nuestro 73 + R1. Si la ventana larga explica la ventaja, se
adopta; si no, la receta de Jaqui merece mirarse entera.

## 7. Resultado de la corrida del 05/12 (exploratorio 2020 + juez 2019)

Detalle: `exploratorio_2020/comparacion_jaqui/resultados.md`, `auto_research/optuna_4meses/decisiones.md`,
`auto_research/rechequeo_4m/decisiones.md`, `auto_research/optuna_largo/decisiones.md`.

Todo con nuestra receta (602 variables, R1, peso 2, r = 0,1, 10 semillas 100–109). Solo cambian los
hiperparámetros y la ventana. Ganancia a 3.900 envíos (millones), misma clase y misma fórmula:

| Mes | 73 + R1 (4 meses) | HP Jaqui, 4 meses (3a) | **HP Jaqui, 10 meses (3b)** | Modelo 4m (4 meses) | Jaqui S1 (su pipeline) |
|---|---|---|---|---|---|
| 202001 | 263,5 | 264,6 | 260,2 | 264,6 | 270,4 |
| 202002 | 28,1 | 34,7 | 38,0 | 34,7 | 36,1 |
| 202003 | 161,2 | 159,0 | 164,5 | 164,5 | 167,5 |
| 202004 | 182,1 | 181,0 | 195,3 | 187,6 | 182,9 |
| **Total** | 634,7 | 639,2 | **657,8** | 651,2 | 657,0 |
| Δ por mes contra 73 + R1 | — | +1,1 (2 de 4) | **+5,8 (3 de 4)** | +4,1 (4 de 4) | +5,6 |
| Entrenamiento del principal por mes | 6,6 min | 21 min | 32 min | 4,3 min | |

(HP Jaqui = su intento 54: 252 hojas, min_data_in_leaf 42, lr 0,0146, 1.054 árboles. Modelo 4m = nuestros
hiperparámetros buscados con 4 meses: 163 hojas, min_data 183, lr 0,0227, 275 árboles.)

**Conclusión:**
1. **La ventaja de Jaqui es modelo grande + ventana de 10 meses.** Con 4 meses su modelo grande no gana (3a); con
   10 sí (3b), según la regla fijada antes (≥ +2,7 M por mes y 3 de 4). Con eso, nuestra receta la iguala
   (657,8 contra 657,0). No son sus variables, ni el percentil, ni su reparación de rotas (R1 no cambió nada en
   estos meses).
2. **Contra el modelo 4m (nuestro principal nuevo), 3b queda +1,7 M por mes y gana 2 de 4: no pasa la regla.**
3. **2020 no decide** (consigna). Además, **no entra en tiempo:** 32 min por mes solo el principal (~36 con la
   sombra), contra un límite de 15 min con 10 semillas.
4. **Nuestra propia búsqueda con ventana larga** (Optuna por ganancia, 201901–05 → 201907; juez agosto con 6
   meses y septiembre con 7, contra el modelo 4m) quedó **descartada: −3,1 M** (−8,0 / +1,8). No encontró un
   modelo como el de Jaqui (eligió 138 hojas, min_data 568), y en 2020 con 10 meses también perdió (−9,9 M en
   total). En 2019 no hay evidencia de que "más meses" ayude.
5. En 2019, el modelo 4m empata con el 73 (−0,55 M), y los re-chequeos con él (peso 1, ventana 6, lag 3,
   tendencia, deltas de todas) dieron todos empate: las decisiones de nuestra receta siguen valiendo.

**Recomendación actualizada para el pipeline grupal:**
- **Principal: modelo 4m** (nuestra receta con hiperparámetros buscados con 4 meses). Ya está en
  `ensayo_2020/correr_ensayo.py` (`--principal 4m`). **8,3 min por mes completo**, y el control contra el código de
  investigación da diferencia 1e-16.
- **Arquitectura de Jaqui:** orquestador, chequeos del archivo, S2 como respaldo y control, reloj por semilla,
  reanudación y dashboard.
- **Su modelo grande con 10 meses, solo si** se valida en 2019 (con la ventana más larga posible) **y** entra en
  el tiempo (habría que medir cuántas semillas entran en 15 min). Hoy no cumple ninguna de las dos.

