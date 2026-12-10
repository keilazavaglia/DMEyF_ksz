# Economía y Finanzas: historial del pipeline final de bajas

Todo lo que se miró para armar el pipeline productivo mensual (competencia 2, datos 2019–2021). La primera
competencia (cerrada el 11/10/2026) está aparte, en `HISTORIAL_COMPETENCIA_01.md`.

## Quién sos y cuál es el problema

*Copiado de `auto_research/PROMPT_ksz.md` (basado en `PROMPT_abierto.md`):*

> Sos un científico de datos que mejora un modelo de bajas de clientes de un banco, probando una hipótesis por vez.
> Escribí todo en español (archivos, hipótesis y resúmenes).
>
> **El negocio.** Cada mes, cada cliente del banco tiene una clase (`clase_ternaria`): CONTINUA (se queda),
> BAJA+1 (se va el mes siguiente) o BAJA+2 (se va dentro de dos meses). A un BAJA+2 todavía se lo puede retener
> con un estímulo. Cada BAJA+2 estimulado deja una ganancia de 1.072.500; cada estímulo enviado a un cliente que
> no es BAJA+2 cuesta 27.500. El modelo ordena a los clientes de un mes por probabilidad de ser BAJA+2 y el banco
> estimula a los primeros de la lista.
>
> **Para qué sirve esto.** Lo que encuentres se va a usar en un pipeline productivo mensual que tiene que procesar
> cada mes en 15 minutos como máximo y correr al menos 2 modelos o estrategias. El objetivo ahora es **mejorar la
> ganancia**; el tiempo de entrenamiento se anota pero no decide.

**Aclaraciones para el pipeline final (KSZ, 04/12/2026):**
- **Los 15 minutos por mes sí deciden.** Lo de "el tiempo se anota pero no decide" valía para el
  auto-research. En el pipeline, un cambio que haga pasar de 15 min por mes no entra, aunque gane. Hay que
  medirlo en las dos máquinas: la PC de KSZ (hoy ~9 min) y la VM en la nube (la que supone la cátedra;
  todavía sin medir).
- **Una hipótesis por vez se mantiene:** un solo cambio por prueba contra el vigente (73 + R1), con la regla
  fijada antes. Excepción: una familia de variables nuevas que expresa una sola idea (por ejemplo, todos los
  tickets promedio monto ÷ cantidad) se prueba junta y se anota como una sola hipótesis.

## Cómo usar este archivo

Registro único de todo lo hecho en `py`, en orden cronológico: qué se probó, qué dio, qué se decidió y dónde
está (archivo y commit). **Cualquier sesión de Claude que empiece a trabajar acá lee primero este archivo**,
para no tener que preguntarle a KSZ ni buscar en las carpetas.

- Fechas y horas en hora de Buenos Aires (UTC−3). Ganancias en millones de pesos (M).
- Δ = diferencia de ganancia contra el modelo vigente de ese momento.
- Commits: del repo de `py` (`main`, remoto `keilazavaglia/DMEyF_ksz`, **público**: nunca subir datos ni
  tokens). Lo que no tiene commit vive solo en la carpeta indicada.
- Detalle fino: cada entrada apunta a su archivo. Resumen técnico del pipeline:
  `PIPELINE_modelos_resultados_pendientes.md` (sección 8 = tabla de todo lo probado).

**Regla de mantenimiento:** cada sesión que termina una prueba o toma una decisión agrega una entrada al
final de la sección 4 (plantilla en la sección 5) y, si cambia, actualiza la sección 1 (estado actual) y la
sección 2 (pendientes). Se agrega; no se borra lo anterior (si algo cambió, se escribe una entrada nueva que
lo diga).

---

## 1. Estado actual (al 04/12/2026, 9:30)

**Modelo vigente: 73 + R1.**
- 73 = iteración 69 del auto-research con 400 árboles: LightGBM binary, 602 variables (152 originales +
  lag 1 y 2 + delta 1 y 2 relativos de los 73 montos), hiperparámetros elegidos por ganancia (num_leaves 122,
  lr 0,0101, min_data_in_leaf 138, feature_fraction 0,463, bagging 0,732), peso 2 a BAJA+2, positivas =
  BAJA+1 y BAJA+2, undersampling de CONTINUA r = 0,1 por árbol, ventana móvil de 4 meses hasta m−2,
  10 semillas (100–109).
- R1 = detector de variables rotas por perfil + reparación con el valor del mes anterior del mismo cliente
  (encadenado hasta 4 meses), antes de lags y deltas. En el pipeline desde el commit `07ad2a0`.
- **Sombra** (segundo modelo, siempre corre): baseline (iteración 0) + montos ÷ mediana del mes, mismas
  10 semillas, también con R1.
- Receta exacta: `auto_research/receta_pipeline.md` y sección 2 de `PIPELINE_modelos_resultados_pendientes.md`.
- Pipeline: `ensayo_2020/correr_ensayo.py` (+ `ensayo_2020/rotas.py`). ~9 min por mes en la PC de KSZ
  (límite de la cátedra: 15 min).
- **El 73 + R1 está en una meseta:** 12+ pruebas seguidas de hiperparámetros, etiquetas, ensambles,
  imputación y selección de variables sin mejora. Si queda ganancia, está en variables nuevas.

## 2. Pendientes abiertos

| Pendiente | Estado | Dónde mirar |
|---|---|---|
| **Corte de envíos: N fijo 3.900 o N óptimo de la última lista medida** | Decide KSZ. Hoy el pipeline usa 5.000 el primer mes y después el N óptimo. La evidencia favorece el fijo (sept. 2019: 256 M contra 251–252 M; 2020 exploratorio: el fijo gana por 5,5 %). Decidir antes de la clase. | `exploratorio_2020/CONCLUSIONES.md` §1; PIPELINE §9 |
| **Ensamble rodante** (0,5 × rango del modelo del mes + 0,5 × rango del modelo del mes anterior) | Decide KSZ si entra al pipeline. Empate +0,2 M, costo ~0 min, deja guardado el respaldo. | `auto_research/tanda_seis/decisiones.md` |
| **Combinaciones del mapa de relaciones** | Espera que KSZ elija (sugeridas: tickets promedio monto ÷ cantidad, consumo ÷ plata disponible, uso del descubierto, deuda de tarjeta ÷ sueldo). Después: probar contra 73 + R1 con la regla de 3 meses, una idea por prueba. | `exploratorio_variables/relaciones.md` |
| **Alarma del corte** | En pausa por pedido de KSZ (03/12). Sin diseñar. Propuesta inicial: si el N óptimo de m−2 sale de [1.950; 7.800] dos meses seguidos, pasar al suavizado. | `exploratorio_2020/CONCLUSIONES.md`, "Pendientes" |
| **Cortes en 2021** | Espera OK de KSZ (necesita predicciones nuevas). | ídem |
| ~~Mover `competencia_02_crudo.csv`~~ | **Hecho el 05/12** (ver cronología, 05/12). | — |
| Pipeline para producción | Falta: controlar columnas y tipos del CSV que llega, revisar la regla de montos por prefijo contra el archivo real, sacar rutas fijas (`C:/Users/keila/datos/ensayo_2020`) para correr en VM, medir la sombra con R1. | PIPELINE §2.b |
| Pipeline de punta a punta 202001–06 + dashboard (reporte acumulativo) | Plan de KSZ (04/12) "por las dudas", después de decidir corte y rodante. | — |
| "Clasesita" de árboles / LightGBM e hiperparámetros jugosos | Pedido de KSZ (02/12). | hilo "Repasar cómo funciona LightGBM" |
| Ideas de otros grupos sin probar | Conteo de subidas (el CV ya se probó el 04/12 dentro de tendencia: descartado); percentil agregado sin sacar el nominal; nulos antes de cambios de definición. Prioridad baja. | PIPELINE §10 |
| Experimento undersampling | Pedirle a la compañera sus `trials_*.csv`. | `Experimentos/CLAUDE.md` |

## 2.b Puntos a revisar (recomendaciones, 04/12/2026)

1. **Medir un mes completo en la VM cuanto antes.** Si tiene menos núcleos que la PC (12), el 73 + la sombra
   con 10 semillas puede pasar los 15 min.
2. **Cerrar el corte (fijo 3.900 contra N óptimo) antes de la corrida de punta a punta**, para no tener que
   repetirla.
3. **Riesgo por cantidad de pruebas (más de 30 contra el mismo vigente):** una mejora chica (menos de ~2 M)
   se confirma en otro mes antes de adoptarla.
4. **Octubre 2019 se mira una sola vez, al final**, con el modelo cerrado.
5. **Plan B en el pipeline:** si un mes se pasa de tiempo, usar el modelo guardado del mes anterior (pierde
   ~1,9 M).

## 3. Cómo trabajar con KSZ (preferencias vigentes)

- Español; nivel profesional, como en un proyecto laboral. KSZ sabe poco del tema: explicar y corregir
  completo. Que escriba corto no significa que quiera respuestas cortas.
- Diseños experimentales: hipótesis, mecanismo, criterio de confirmar/refutar fijado **antes** de correr
  (y commiteado), alternativas, autocrítica y limitaciones. Una sola modificación por prueba contra el
  vigente, semillas pareadas.
- Guiar a KSZ a razonar y proponer, no solo darle lo resuelto (24/11). Excepción: en el auto-research
  decide Claude (29/11).
- **No correr nada en paralelo:** un hilo trabajando a la vez (01/12).
- **Octubre 2019 reservado** para medir el modelo final una sola vez; KSZ no quiere mirar ideas en octubre.
- **La orden de correr (Remote Control) la escribe KSZ en el hilo.** Avisar antes de correr o modificar
  algo (qué y cuánto tarda) y esperar el OK.
- Regla de decisión vigente: julio + agosto + septiembre 2019, 10 semillas pareadas, margen ~1,9 M
  (descartado si pierde más de 1,9 M, mantenido si gana más, empate en el medio).
- Una hipótesis por vez contra el vigente; una familia de variables de una sola idea cuenta como una
  hipótesis. Los 15 min por mes deciden, medidos en la PC y en la VM (04/12).
- Lo de 2020/2021 es **exploratorio** ("medio trampa"): va en `exploratorio_2020/`, separado de lo oficial;
  KSZ decide qué pasa al pipeline.
- El profesor: está mal decir que el dataset está "desbalanceado"; no usar esa palabra.
- Datos pesados fuera de OneDrive, en `C:\Users\keila\datos\`. Estudios de Optuna en `C:/Users/keila/optuna/`.

---

## 4. Cronología

### Octubre 2026 — Primera competencia (cerrada el 11/10)

Predecir quién recibe estímulo en 202108 (`competencia_01.parquet`). Detalle completo, fuera del repo, en
`HISTORIAL_COMPETENCIA_01.md`.

- **05/10–08/10** — Modelo base, lags, receta del profesor, Optuna, Montecarlo, drift, ensambles (z002–z020).
  Hallazgos: juntar BAJA+1 y BAJA+2 como positivas sirve; z012 estaba sobreajustado a 202106.
  Commits `18aa7cd` … `506106c`.
- **10/10** — z021–z027: curva de N, importancia, nuevas variables por grupos: ninguna se adopta.
  Commits `0b3f7d8` … `1a6aadc`.
- **11/10** — z028 (Optuna juntando bajas, 5 semillas por trial). **Entrega final: submit 45** = ensamble de
  70 LightGBM, BAJA+1 + BAJA+2, corte 11.500 envíos, público 104,61. Commits `043331f` … `a2479a4`.
  CLAUDE.md queda fuera del repo (local).

### Noviembre 2026 — Experimento colaborativo de undersampling (con una compañera)

Tema de KSZ: undersampling de CONTINUA. Consigna: train 201903–06, valid 201908, test 201910, AUC,
lag + delta 2. Entrega: video grupal. Carpeta `Experimentos/` (la rama propia `undersampling_ksz/` y el repo
de la compañera tienen git aparte).

- **10/11** — Armado de carpetas, fork y rama. Propuesta en `Experimentos/EXPERIMENTO_UNDERSAMPLING.md`
  (sección 5): Exp 1 = r fijos con un Optuna por r; Exp 2 = Optuna elige r; H1 tiempo (ahorro ≥ 30 %),
  H2 no inferioridad en AUC y ganancia; 20 semillas pareadas en 201910. Commits `c9e90ac`, `5dbdef6`.
- **10/11** — Pruebas propias (`Experimentos/pruebas_ksz/prueba_control.py`): lr 0,01 hace ~4× más árboles
  que 0,05; r no cambia la cantidad de árboles; min_data_in_leaf 20 empeora. δ provisorio AUC 0,002,
  ganancia ≈ 4,4 M.
- **13/11** — Indicación del tutor: el r se aplica **antes** de LightGBM (recorte previo), r ganador = el más
  chico sin pérdida significativa; se espera ~2 %. Prueba recorte previo vs sorteo por árbol (jul/ago/sep,
  10 semillas): r = 0,1 previo −66 % de tiempo sin perder; r = 0,02 −78 % pero −10/−6 M en jul/ago.
- **Nota del profesor:** el % de sampling es un hiperparámetro, el sorteo es por árbol
  (`neg_bagging_fraction`) y el objetivo es bajar el tiempo, no ganar más.
- **~20–21/11** — Slides, guion y animación para el video (`Experimentos/slides_*.html`, `guion_vf.md`,
  `animacion_undersampling.html`).
- **Resultado final de la compañera** (15 valores de r, un Optuna por r): el más rápido que conserva la
  ganancia es r = 2,5 % (−71 % de tiempo); **se usa r = 10 %** (−69 % de tiempo, cumple con margen en
  agosto y octubre). Recorte previo r = 0,1 falla en octubre. → **Decisión: undersampling por árbol con
  r = 10 % en todos los modelos.**
- **30/11** — Prueba de escalado (r = 0,1 con min_data_in_leaf × 9,1, octubre): −0,8 % de ganancia, no
  concluyente, tarda 2,4× más. → Se queda el undersampling simple. `Experimentos/prueba_escalado/`.

### 29/11–30/11 — Auto-research (datos 2019, `competencia_02`)

Claude decide solo (delegado por KSZ), una hipótesis por iteración, juez 201908, regla en
`auto_research/regla.md`. Prompt: `PROMPT_abierto.md` y `auto_research/PROMPT_ksz.md`.
Resumen: `auto_research/RESUMEN_FINAL.md`; detalle: `auto_research/conclusiones.md`, `resultados.tsv`,
`resumen_bloque_1/2/3.md`. (El auto-research no tiene commits propios en el log de `main`.)

- **Bloque 1 (29/11, 14:53–20:25)** — Baseline (it. 0): 203,9 M en 201908. Ruido medido: δ = 2,44 M.
  **It. 7: hiperparámetros elegidos por ganancia en vez de AUC, +5,3 M (mantenido).**
  **It. 21: deltas relativos de los montos, +6,0 M (mantenido).** Empates/descartes: rotas → vacío,
  percentil, 6 meses de train, ratios de negocio, canaritos.
- **Bloque 2 (29/11 20:50 – 30/11 02:10)** — Cambio de regla (control de los primeros 5.000).
  **It. 49: solo deltas relativos de montos, 602 variables, +3,1 M (mantenido).** Variables sugeridas por KSZ
  (eventos, rachas, ventanas, aceleración, clusters): ninguna se mantiene.
- **Bloque 3 (30/11, 02:12–07:05)** — **It. 69: peso 2 a BAJA+2, +3,7 M (mantenido; vigente final 222,0 M).**
  It. 72 = 69 + rotas → vacío (empate). **It. 73 = 69 con 400 árboles** (igual, 30 % más rápido).
  Calibraciones: ruido de especificación 2σ = 3,3 M (mayor que el margen).
- **30/11 — Test final (201909 + 201910, una sola vez, `plan_test_final.md`)**: media test 0 = 268,3,
  7 = 271,6, 69 = 270,6, 73 = 270,5. Lo único que se sostiene claro: **0 → 7** (+3,3 M meseta, +9,8 M corte
  ciego). Con corte fijo, 69 le gana al baseline +6,3 M. Lección: decidir con un mes engaña (maldición del
  ganador, ruido de especificación). → Recomendado 69, rápido 73.
- **30/11 — Re-juicio** (julio + septiembre) de 18 cambios empatados o descartados y **clusters** (6 variantes):
  nada nuevo se mantiene. `auto_research/rejuicio/`, `auto_research/clusters/`.
- **30/11 — Análisis del dataset 2019** (descripción, clase, faltantes, familias, importancia del 69).
  `analisis_dataset/`. Commit `3a97aad`.

### 01/12 — Semillas, ensayo 2020 y análisis de errores

- **Decisiones de KSZ:** principal = **73** (empata con 69 y es más rápido). Sombra = baseline + montos ÷
  mediana del mes (rechazó la iteración 7 como sombra). Ventana móvil de 4 meses (3 y 6 peores).
  **No correr en paralelo.**
- **Inflación 2019** (sobre el 69): ÷ mediana −1,8 M (empate), percentil −6,6 M, IPC −2,6 M (descartados).
  La mediana queda solo para la sombra. `auto_research/inflacion/resumen.md`.
- **Semillas** (30 semillas × 3 meses, 69 y 73): la regla daba N = 20, pero la ganancia se estabiliza desde
  10. **Decisión de KSZ: 10 semillas.** `auto_research/semillas/resultados/`. Commits `57a454e`, `0f7cc1d`,
  `438ab56`.
- **BAJA+3 como positiva:** +0,9 / +1,8 M, empate (no se adopta). `auto_research/baja3/`.
- **Ensayo estricto 2020** (202001–202009, configuración congelada): 8,7–9,0 min por mes; ganancia del
  pipeline = oráculo al peso; 202002 con 213 BAJA+2 (corte heredado 5.000, 14 % del mejor); **202006 llega
  con 47 variables rotas** (la principal le gana a la sombra por 33 M); el AUC baja de 0,94 a 0,90–0,91.
  Bug: `numero_de_cliente` en notación científica (`4.8e+07`) → leer como decimal y pasar a int64.
  `ensayo_2020/registro.md`, `ensayo_2020/resultados/resumen.md`. Commits `2f94867`, `9bb3554`, `620f046`
  (congelado), `f950073` (corrida).
- **Análisis de errores del 69** (201907–10): ~1/3 de las bajas no son predecibles con los datos del mes (se
  apagan recién en m+1). Segmentar por sueldo (−3,0 M), fuga de plata, gemelos, corte adaptativo (−3,0 M),
  desvío contra su historia (−1,6 M) y especialista para activos estables (AUC 0,836 vs 0,847): ninguno
  mejora. Corte por probabilidad: empate. Commits `fdd435a`, `d081add`, `08eabc8`, `2bfbd5f`, `bfa2d13`.

### 02/12 — Cierre del auto-research y doc del pipeline

- **Pesos por Optuna (grupo Targets) e ideas del grupo Histórico:** empate contra el 69.
  `auto_research/pesos_optuna/`, `auto_research/historico_grupo/`.
- **Cambio de regla:** se juzga con julio + agosto + septiembre (margen ~1,9 M). Lag 3: +3,0 M sobre la it. 7,
  pero sobre el 69 empate (+0,3 M). Combinado de todos los empates re-optimizado: −0,1 M (empate).
  `auto_research/lag3_69/`, `auto_research/combinado/`.
- **Doc "Pipeline de bajas: modelos, resultados y pendientes"** (artifact
  https://claude.ai/artifact/TbRu2wC7RrU9BzMUG5jtUw, copia `PIPELINE_modelos_resultados_pendientes.md`) y
  `auto_research/receta_pipeline.md`. KSZ: la sombra siempre corre, mínimo 10 semillas; si falta tiempo,
  usar el modelo guardado del mes anterior.
- Revisión de la imputación Ridge de otro grupo (+5,17 M poco robusto).

### 03/12 — Exploratorio 2020, variables rotas (R1) e hiperparámetros del 73

- **Se abre `exploratorio_2020/`** ("medio trampa", separado de lo oficial; KSZ decide qué pasa).
  `exploratorio_2020/CONCLUSIONES.md`. Commits `648b3cd`, `de0dbc0`, `efee496`, `f76d20f`.
- **Reglas de corte en 2020** (202003–09, probabilidades del ensayo): **gana el fijo 3.900**; último óptimo
  −5,5 %, suavizado −2,8 %, probabilidad −14,7 % (principal). → Pendiente decisión de KSZ. Alarma del corte:
  en pausa. Commits `3314343` (regla), `51320b0` (resultado).
- **Rotas en 202006–09:** R1 (mes anterior) **+3,6 M** de media; vacío −4,1 M; indicador y mediana empatan.
  Encadenado de 3 a 4 meses (pedido de KSZ, posterior). Commits `4a6a6b6`, `1473fef`, `1276e88`.
- **Rotura inducida en 2019** (2 variables, k = 1 a 4): pierde menos que el ruido; no sirve para juzgar el
  encadenado. Commits `60d88d0`, `e2e6e7a`.
- **R1 contra el 73 con la regla de 2019:** **mantenido, +2,1 M, gana los tres meses.** Commits `b3a20e3`,
  `e717286`. → **Decisión de KSZ: R1 entra al pipeline** (reemplaza "rotas → vacío"), sin mirar octubre.
- **Hiperparámetros del 73** (hilo "Probar hiperparámetros del modelo 73"), todo contra el 73:
  - max_depth 10 / 14: −1,6 / −1,0 M, empate; no se re-busca. Commits `4f37899` … `107ad79`.
  - Bagging de las bajas: +0,2 / −0,6 M, empate. Commits `a6524d4`, `4e7b9c5`.
  - Optuna chico de forma: −0,95 M, empate. Commits `77a11ca`, `d0cf0aa`.
  - BAJA+1 blanda 0,5 / 0,3 y peso 0,3: −2,3 / −3,5 / −1,8 M. **Ojo:** `cross_entropy` y `lambdarank` apagan
    `pos/neg_bagging_fraction` sin aviso. Commits `bed4c3c`, `1ae9e98`, `0b6d700`.
  - Modelo solo con bajas (idea de KSZ): AUC 0,70, en junio gana a = 0; frenado por regla. Commits
    `4174682`, `50b43d0`, `9c23952`.
  - path_smooth 50 −0,6, bynode 0,5 −1,6, max_bin 63 −1,1 (empates); extra_trees −10,2 / −7,0 con 800
    árboles (descartado). Commits `c467603`, `461d44a`, `6c35d83`.
  - **Nada le gana al 73.**
- **Descartado sin correr por KSZ:** recorte 10 % de CONTINUA con ranking / RF (antecedentes de otros grupos:
  lambdarank −10,5 M, it. 60 −4,3 M, recorte fijo −8,1 M), XGBoost / CatBoost y la segunda etapa del
  "estilo ganador" ("es de otra persona"). Commits `f21627c` … `52c2076`.

### 03/12 noche – 04/12 — Tanda de seis, inflación 2020 y mapa de relaciones

- **Tanda de seis contra 73 + R1** (auto-research delegado; plan `b5bdb8e`, resultado `223185b`,
  `auto_research/tanda_seis/decisiones.md`): ensamble con la sombra −6,2 M (la sombra sola −14 M);
  indicador de reparada −1,7 (empate); Ridge en vez de R1 −2,0; variables del 95 % −2,3 (pero entrena en la
  mitad de tiempo: palanca si falta tiempo); meses recientes × 0,8 −2,3; **ensamble rodante +0,2 (empate)**.
  Ninguna se mantiene → el 73 está en meseta. KSZ pidió guardar el rodante como candidato (`e43c93c`).
- **Inflación 2020 sobre 73 + R1** (exploratorio, 202004–09; plan `9757c20`, resultado `84f4dc2`):
  mediana −4,0 M, percentil −9,7 M, IPC −2,4 M por mes. Todas pierden → montos nominales, pipeline sin
  cambios. `exploratorio_2020/inflacion/`.
- **Mapa de relaciones entre variables** (hilo "Buscar relaciones entre variables"; plan `e2e6206`,
  resultado `3494a9d`, `exploratorio_variables/relaciones.md`): 98 % de pares casi independientes; cantidad
  y monto se parecen solo porque los dos son 0 → pista principal **monto ÷ cantidad (ticket promedio)**; no
  hay relaciones no lineales escondidas; pares que el 73 usa juntos (descubierto × cuenta corriente lift 4,3,
  mora Visa × transacciones lift 2,5). **Espera que KSZ elija combinaciones.**
- **04/12, 9:25 — R1 commiteado en el pipeline** (`07ad2a0`): detector de perfil + mes anterior en los dos
  modelos (`ensayo_2020/rotas.py`, `correr_ensayo.py`, `--rotas ninguna` reproduce el ensayo congelado).
  Doc del pipeline actualizado con la sección 8 "Todo lo probado o descartado".
- **04/12 — Este historial** (`HISTORIAL.md`) y regla en `CLAUDE.md` de agregar una entrada por cada prueba
  terminada o decisión tomada (pedido de KSZ). Commit `19cb61b`. Después, título del proyecto, introducción
  del prompt del auto-research y dos aclaraciones de KSZ: los 15 min por mes deciden (PC y VM) y se mantiene
  una hipótesis por vez (una familia de variables de una sola idea cuenta como una).

- **04/12, 19:25–19:40 — Tendencia de 9 variables sobre 73 + R1** (hilo "Probar tendencia de variables
  principales"; pedido de KSZ, sin baseline; plan `7d12790`): 27 columnas (pendiente ÷ nivel, coeficiente de
  variación y meses seguidos en baja, ventana de 4 meses m−3 … m; 6 no se puede porque 2019 empieza en 201901)
  para mcaja_ahorro, ctrx_quarter, mtarjeta_visa_consumo, ctarjeta_visa_transacciones, Visa_mpagospesos,
  mcuentas_saldo, mcuenta_corriente, mpayroll y cpayroll_trx. Regla de la tanda de seis. Resultado: meseta
  −5,1 / −0,9 / −1,0 M (jul / ago / sep), **media −2,3 M → descartado**. Informativo: corte fijo 3.900 +1,1 /
  −2,2 / +1,1 (media 0); AUC sube los tres meses (+0,0002 / +0,0011 / +0,0026); el modelo las usa
  (ctrx_quarter_pend4 puesto 5 en ago-sep; 5–8 % de la importancia); recall y precisión en 3.900 iguales
  (±1 BAJA+2); peor mes agosto en los dos (38,2 % vs 38,0 % de la máxima). Tiempo extra ~2 s por mes.
  Lectura: la tendencia ordena un poco mejor el total (AUC) pero no mejora la punta de la lista, que es donde
  está la plata. → No entra al pipeline. Pendiente posible: ventana de 6 meses en el exploratorio 2020.
  Archivos: `auto_research/tendencia/` (`resultado.json`, `metricas.json`, `log.txt`).
- **04/12 — Ficha corta `MODELO_VIGENTE.md`** (pedido de KSZ para gastar menos uso): receta del 73 + R1,
  sombra, script, corte, juez y métricas estándar del reporte. CLAUDE.md (local) ahora la manda a leer primero
  y abrir este historial solo para algo puntual. **Desde ahora cada prueba informa además** (sin cambiar la
  regla): % de la ganancia máxima, peor mes, AUC, precisión y recall en la lista y BAJA+2 del mes; si queda
  dudosa, se analiza con KSZ antes de decidir.

- **04/12, 19:45–19:50 — Tendencia: análisis del AUC y 6 meses sin correr** (mismo hilo). La suba del AUC de
  la tendencia de 4 meses es real en septiembre (+0,0026 contra un desvío entre semillas de ~0,0007), pero viene
  de BAJA+2 de abajo de la lista: entre 3.000 y 5.000 envíos la diferencia es de ±1–2 BAJA+2 y cambia de signo
  (con 2.000 envíos gana los tres meses, pero es un corte elegido mirando los datos: solo pista). La de 6 meses
  no se puede probar limpia en 2019 (la historia empieza en 201901: el train tendría la tendencia incompleta) y
  en 2020 no sirve para decidir (la consigna define los modelos solo con 2019). Plan y script de 6 meses en 2020
  quedaron listos sin correr (`exploratorio_2020/tendencia6/`, commit `5455787`). → **KSZ: no correr nada.**
  Recomendado: contar la tendencia como exploración en el reporte o la clase.

- **04/12, 19:59–20:15 — Corte proporcional a las bajas esperadas** (mismo hilo; pedido de KSZ; plan
  `9c53642`): corte = 3.900 × suma de probabilidades del mes ÷ suma promedio en los meses de train, contra el fijo
  3.900 con las mismas predicciones del 73 + R1 (control de reproducción: diferencia 4e-16). 2019 (juez): ratios
  0,945 / 1,006 / 1,049 → cortes 3.687 / 3.923 / 4.091; Δ −0,7 / +0,5 / −3,1 M, **media −1,1 M → empate**. El
  ratio no sigue a las bajas reales: julio tiene más BAJA+2 (656) y el ratio más bajo; agosto, menos (543) y ratio
  ~1. 2020 (exploratorio, referencia = 3 meses anteriores, principal del ensayo sin R1): media −20,2 M, gana 1 de
  6; **202006 (47 rotas) da ratio 2,58 → 10.069 envíos y −88 M.** Lectura: la suma de probabilidades no anticipa
  cuántas bajas hay, pero salta fuerte cuando los datos se rompen. → **Corte fijo 3.900 se queda; la suma de
  probabilidades va al reporte como alarma** (no como regla de corte). KSZ: "vemos qué da y fin".
  Archivos: `auto_research/corte_proporcional/` (`resultados_2019.csv`, `resultados_2020_exploratorio.csv`).

- **04/12, 20:15–20:45 — Comparación con el pipeline de Jaqui** (hilo "Comparar el pipeline de Jaqui con el
  nuestro"; solo lectura, nada corrido): repo `JaquelineGirabel/dmeyf2026_original`, rama `feature/pipeline`,
  `pipeline_c2`. Su receta: 760 variables (lag/delta de todas), rotas = valor único → mes anterior, montos a
  percentil, BAJA+1+2 sin peso, US 10 % por árbol, Optuna por AUC (201901–08 → 201909, intento 99: 219 hojas,
  482 árboles), un mes de validación (S3 con 4 meses sin entrenar aún), ventana 10 meses, corte 3,1 % (≈ 4.050),
  2–5 semillas; S1 reentrena, S2 = modelo 2019 fijo (respaldo y control), dashboard de 6 pestañas, chequeos del
  archivo, reloj por semilla, reanudación. Lo que la separa del 73 + R1 en modelo ya perdió en nuestras pruebas
  (percentil −6,6 / −9,7 M; elegir por ganancia +5,3 M; peso BAJA+2 +3,7 M) o no se probó (10 meses). En
  ingeniería ella está mucho mejor. Números no comparables (su test es 201910, que no miramos; máquinas y
  semillas distintas). → **Recomendado:** su arquitectura + nuestra receta como elegida + su S2 como respaldo;
  antes, comparar las dos en 202001–04 cruzando listas con la clase (sin entrenar). Decide KSZ.
  Archivo: `COMPARACION_PIPELINE_JAQUI.md`.

- **04/12, 20:25–21:00 — 73 + R1 en 202001–04 y tiempo de la ventana de 10 meses** (hilo de la comparación con
  Jaqui; exploratorio 2020; pedido de KSZ "agrega r1... y para probar 10 meses cuánto tarda"). Receta nominal sin
  cambios; control 202004 = nominal guardado (1e-16). Clase de 201905–10 por presencia, verificada idéntica al
  oráculo. A 3.900: 263,5 / 28,1 / 161,2 / 182,1 = **634,7 M** (sin R1, 635,8; Jaqui S1, 657,0 → **−5,6 M por
  mes**, pierde los 4 meses). R1 no explica la ventaja de Jaqui. Tiempo 10 meses (1 semilla, 202004): 74 s contra
  39 s con 4 meses, RAM 7,4 contra 5,2 GB → ~13 min por mes con el 73 y 10 semillas.
  Archivos: `exploratorio_2020/comparacion_jaqui/resultados.md`. Commit `7d50165`.

- **04/12, 21:01–21:43 — Optuna con 4 meses sobre el 73 + R1 ("modelo 4m")** (mismo hilo; pedido de KSZ: los
  hiperparámetros del 73 se buscaron con 2 meses y sobre el baseline; ¿estaban mal para 4?). Plan y regla
  `7727f7d`/`5eeeaff`/`22fdb8d`. Búsqueda por ganancia 201901–04 → 201906, 50 intentos, top 5 re-medidos con
  5 semillas; juez jul/ago/sep, 10 semillas pareadas (control de reproducción: diferencia 0). Elegido: 163 hojas,
  min_data 183, lr 0,0227, 275 árboles (lr × árboles 6,3 contra 4,0). Los 5 finalistas (51 a 205 hojas) dan lo
  mismo: meseta. Juez: −0,40 / +0,38 / −1,64 M, **media −0,55 M → empate**; AUC +0,0004 (no DUDOSO). → **El 73
  se queda; las pruebas anteriores siguen valiendo.** Con 4 meses, Optuna no pide un modelo grande (Jaqui:
  252 hojas, min_data 42). La hipótesis "grande + ventana larga" sigue abierta (3a/3b). Nueva preferencia de KSZ:
  informar AUC (y Δ AUC pareado por semilla) al lado de la ganancia, con la marca DUDOSO.
  Archivos: `auto_research/optuna_4meses/decisiones.md`.

### 05/12 — Modelo 4m al pipeline, re-chequeos y 3a

- **05/12, 00:47 — Decisión de KSZ: el modelo 4m pasa a ser el principal** ("igual hay que reemplazar con lo de
  4... para que sea más coherente"). Empata con el 73 (−0,55 M) y sus hiperparámetros se buscaron con la misma
  ventana (4 meses) y la misma receta que usa el pipeline. `ensayo_2020/correr_ensayo.py`: nueva opción
  `--principal 4m` (por defecto; `073` queda como referencia). Solo cambian los hiperparámetros (163 hojas,
  min_data 183, lr 0,0227, bagging 0,907, 275 árboles); la sombra no cambia. Control (estado de prueba
  `datos/ensayo_2020/prueba_4m`, llegada de 202004): la predicción del principal = la del código de investigación
  (diferencia 1e-16). **Tiempo del mes completo: 8,3 min** (principal 4,6, sombra 3,5; antes ~9). 202004 a 3.900:
  187,6 M (73 + R1: 182,1; un mes, exploratorio). **Nota: todas las pruebas previas se hicieron con
  hiperparámetros del 73 (buscados con 2 meses sobre el baseline); el modelo 4m empata, así que siguen
  valiendo; los re-chequeos del 05/12 lo verifican.** Archivos: `MODELO_VIGENTE.md`,
  `auto_research/optuna_4meses/control_pipeline.json`.

- **04/12 23:22 – 05/12 00:03 — Re-chequeos con el modelo 4m** (plan `330b808`, corrección de código `8964a5c`
  antes de mirar resultados: la primera corrida juzgaba contra el 73). Una modificación por vez contra el modelo
  4m, juez jul/ago/sep, 10 semillas (control: diferencia 0). Peso 1: −0,63 M; ventana 6: −0,87 M; lag 3: −0,99 M;
  tendencia: −1,72 M; deltas de todas: −1,57 M → **todos empate, ninguno DUDOSO**. → Las decisiones tomadas con
  el 73 siguen valiendo con el modelo 4m. Archivos: `auto_research/rechequeo_4m/decisiones.md`.

- **04/12 21:54–23:22 — 3a: 73 + R1 con los hiperparámetros de Jaqui (intento 54), ventana 4, 202001–04**
  (exploratorio; regla del 2 × 2 fijada antes: gana con ≥ +2,7 M por mes y ≥ 3 de 4). Δ a 3.900 contra el
  73 + R1: +1,1 / +6,6 / −2,2 / −1,1 → **media +1,1 M, gana 2 de 4: no gana.** Tarda ~21 min por mes (×3,2).
  3b (10 meses) falló la primera vez (faltaba 201812 para los lags de 202001); se arregló y se volvió a lanzar
  el 05/12. Archivos: `exploratorio_2020/comparacion_jaqui/resultados.md`.

- **05/12, 01:30 — `competencia_02_crudo.csv` fuera de OneDrive** (pedido de KSZ: "cambia de lugar entonces el
  crudo"). Ya había una copia en `C:/Users/keila/datos/competencia_02_crudo.csv`: mismo tamaño (2.318.990.633
  bytes) y mismo SHA-256 (`60761a69b6f256b852675532293c4da3d9f10728054a64ea3501b4996f34b4b1`). Se borró solo la
  de `py/` (no estaba en git). Rutas actualizadas a la de `datos/`: `analisis_dataset/errores/errores_extra.py`
  (único código que leía la de `py/`), el uso de `auto_research/preparar_datos.py` y
  `preparar_datos_arreglo.py`, y `auto_research/receta_pipeline.md` (estos tres no están versionados).
  `ensayo_2020/preparar_ensayo.py` y los experimentos ya usaban la de `datos/`.

- **05/12, 01:26–03:39 — 3b: 73 + R1 con hiperparámetros de Jaqui y ventana de 10 meses, 202001–04**
  (exploratorio; regla del 2 × 2). Δ a 3.900 contra 73 + R1: −3,3 / +9,9 / +3,3 / +13,2 → **+5,8 M por mes,
  gana 3 de 4: GANA**; con 3a sin ganar, **"modelo grande + ventana larga" queda confirmado**. Total 657,8 M,
  igual que Jaqui (657,0). Contra el modelo 4m (v4, 651,2): +1,7 M por mes, 2 de 4 (no pasaría la regla).
  Tarda 32 min por mes solo el principal: no entra en 15 min con 10 semillas.
  Archivos: `exploratorio_2020/comparacion_jaqui/resultados.md`.

- **05/12, 03:39–05:30 — Tarea 6: Optuna con ventana larga** (corrió porque ganó 3b; plan `8964a5c`). Búsqueda
  201901–05 → 201907: 138 hojas, min_data 568, lr 0,0132, 686 árboles, feature_fraction 0,14 (no se parece al de
  Jaqui). Juez contra el modelo 4m: agosto (6 meses) −8,0 M, septiembre (7 meses) +1,8 M → **media −3,1 M:
  descartado**. Complemento 2020 (10 meses): −9,9 M en total contra el modelo 4m. → No cambia nada: el modelo 4m
  sigue. La ventaja de 3b es de ese modelo grande en particular, no de "más meses" en general.
  Archivos: `auto_research/optuna_largo/decisiones.md`.

- **05/12, 11:25–12:05 — Prueba 2 de la lista: recencia y máximos** (pedido de KSZ: "hacé la 2"; la 1, cocientes y
  validación adversarial quedan pendientes). Modelo 4m + 20 columnas calculadas después de R1: meses seguidos
  en cero (= meses desde el último uso) de 10 cantidades de uso, y valor ÷ máximo de los últimos 6 meses de
  10 montos y `ctrx_quarter`. Juez de siempre contra el modelo 4m, 10 semillas (plan `e253ecb`; control
  diferencia 0). **2019: Δ meseta +0,2 / +1,0 / +3,4 → media +1,55 M, gana los 3 meses pero < 1,9 M: empate**
  (a 3.900: +3,3 M; Δ AUC +0,0008, no DUDOSO). `ctrx_quarter_ratiomax6` fue la variable n.º 1 en ago/sep; las de
  meses en cero, casi sin uso. **2020 exploratorio** (pedido de KSZ, plan `3327825`; historia completa, para
  probar la limitación de la historia corta de 2019): a 3.900 −3,3 / +1,1 / −4,4 / −5,5 → **−3,0 M por mes, gana
  1 de 4: no gana**. → No entra al pipeline; el modelo 4m sigue igual.
  Archivos: `auto_research/recencia_maximos/decisiones.md`, `exploratorio_2020/recencia_maximos/`.

- **05/12, 21:55 — N fijo recalculado con el modelo 4m** (pedido de KSZ: "vamos a usar 4 meses, deberíamos tener
  N fijo con 4 meses"). Sin entrenar: predicciones guardadas del 4m (10 semillas) en jul, ago y sep 2019; curvas
  suavizadas como la meseta y sumadas; N = máximo de la suma (plan en `n_fijo_4m/plan.md`, regla fijada antes).
  **Resultado: N = 4.080** (crudo 4.651). Óptimos por mes 4.814 / 4.064 / 3.449. Con 4.080 se logra 99,1 / 100 /
  99,0 % de la máxima de cada mes; con 3.900, 98,5 / 99,8 / 99,4 %. Plano (suma a < 1 M): 3.910 a 4.334; 3.900
  queda afuera por 10 clientes, con −1,09 M en la suma (−0,36 M por mes, muy por debajo del margen de 1,9 M del
  juez). Por semilla sola: 3.926 a 4.734 (mediana 4.149). 2020 exploratorio (ene–abr, no decide): máximo en
  3.152; 4.100 pierde 5,7 M contra 3.900 en los 4 meses, casi todo en febrero (óptimo 1.655) y marzo.
  → Por la regla fijada se propone **4.100**, aunque en la práctica es un empate con 3.900. Decide KSZ; el
  pipeline no se tocó. Archivos: `auto_research/n_fijo_4m/` (`resultado.json`, `curvas_2019.csv`, `log.txt`).

### 06/12 — Pipeline productivo (estructura de Jaqui)

- **06/12 — Pipeline productivo armado y cargado con 2019** (hilo "pipeline productivo", rama `pipeline`). Se copió
  el pipeline de Jaqui (`pipeline_c2`, commit `b4b6878` sin cambios) y se adaptó a nuestras estrategias: **S1**
  principal (4m reentrenado cada mes, ventana m−5..m−2, 10 semillas, escribe la salida), **S2** congelada (misma
  receta, 201906–09, respaldo y control "¿sirve reentrenar?"), **S3** sombra (baseline + rotas + ÷ mediana). Corte
  fijo **4.100** para las tres. Decisiones de KSZ: 2019 se carga de una vez con `setup` (como Jaqui) y 2020 entra de a
  un mes por `input/`; **nada frena el mes por datos** (ids ilegibles a cuarentena, repetidos la primera fila);
  **rotas y reparación de Jaqui** (un solo valor para todos; valor del mes anterior sin tope); nuestro detector y los
  "vacíos de golpe" a puntos a revisar; sin Optuna ni ensamble rodante. Resultado: `setup` 6 min (1.563.565 filas,
  201911 sin BAJA+2, 201912 sin clase); **variables idénticas al auto-research** en 201905, 201910 y 201911 (las dos
  recetas, con las rotas del pipeline); prueba rápida 202001–202002 (2 semillas) OK de punta a punta y tablero sin
  errores; `train` real 17 min (S2 28 s por semilla; S3 ≈ 19 s). → Falta que KSZ cargue 2020 de a un mes en vivo
  para medir tiempos y decidir el mínimo de semillas. Archivos: `pipeline/DISENO_PIPELINE.md` (diseño y decisiones),
  `pipeline/README.md`. Commits: `ff0e955`, `c2d936e`.

- **07/12 — Modelo 4m + delta 1 del resto** (pedido de KSZ, "Hacelo"; plan `5bcbe03` fijado antes). Una
  modificación contra el 4m: + delta 1 absoluto de las variables que no son montos (681 variables); juez jul/ago/sep,
  10 semillas pareadas, control diferencia 0. Δ meseta +4,5 / −3,5 / +0,1 → **media +0,33 M: empate**; Δ a 3.900
  +2,57 M; Δ AUC +0,0004 (dentro del ruido entre semillas, no DUDOSO). Con "deltas 1 y 2 de todas" (−1,57 M, 05/12)
  completa el cuadro: ningún delta del resto mejora al 4m. → Se mantiene el 4m sin cambios. ~10 min.
  A corte 4.100 (el vigente; pedido de KSZ, mismas predicciones): +4,4 / −1,1 / +2,2 → media +1,83 M, pierde agosto:
  tampoco pasaría la regla. Control: a 3.900 reproduce el resultado original.

- **07/12 — EXPLORATORIO, off the record: S1, S2 y S3 del pipeline en octubre 2019** (mes reservado; pedido de
  KSZ; **no decide nada**). Código del pipeline tal cual sobre una copia del almacén
  (`datos/pipeline/store_oct2019_offrecord`), 201910 como backtest, corte 4.100, 632 BAJA+2. S1 (201905–08):
  **290,95 M**, AUC 0,9224 (máximo 296,0 M a N 4.516); S2 (congelada 201906–09): **282,15 M**, AUC 0,9216; S3
  (sombra): **294,25 M**, AUC 0,9242 (máximo 300,2 M a N 3.764). La sombra le gana a S1 por 3,3 M en este mes; en
  201911–202004 S1 ganó o empató todos los meses medidos. Un mes no cambia la estrategia principal.
  Archivos: `auto_research/oct2019_offrecord/` (correr.py, resultado.json, log).
  Archivos: `auto_research/delta1_4m/` (plan, correr.py, resultado.json, log).

- **07/12 — Modelo 4m + ticket de débitos automáticos** (hilo de variables; pedido de KSZ, "probá ticket promedio
  de débitos"; plan `06c1fa8` fijado antes). Idea del mapa de relaciones y de mirar las bajas: la mediana del monto
  por débito de los BAJA+2 es 75–216 $ en 201903–06 (y 111/431 en ago/sep) contra ~1.000 de los CONTINUA; solo el
  20 % de las bajas tiene débitos en la cuenta. Una modificación: + ticket (mcuenta ÷ ccuenta_debitos_automaticos),
  su lag 1 y 2 y deltas relativos 1 y 2 (607 variables). Juez jul/ago/sep, 10 semillas pareadas, control diferencia 0.
  Δ meseta −1,8 / +1,3 / +0,0 → **media −0,18 M: empate**; Δ a 3.900 +1,47 M; Δ AUC −0,0003. → Se mantiene el 4m.
  Lectura: la señal fuerte (dejó de tener débitos) el modelo ya la ve con la cantidad; el ticket afecta a ~120
  bajas por mes. Archivos: `auto_research/ticket_debitos_4m/`; descriptivos en `exploratorio_variables/`
  (`relaciones.md`, `tickets_bajas.py`, `debitos_bajas.py`).

- **07/12 — EXPLORATORIO: análisis de errores del 4m** (hilo de variables; pedido de KSZ, "sí"; plan `6ed23e3`).
  Jul/ago/sep 2019, lista de 4.100, predicciones guardadas del juez. Por mes ~300–390 TP, ~240–280 FN, ~3.300 FP.
  FP contra TP: 7 variables separan (saldo, cuenta corriente, caja de ahorro, préstamo): la baja atrapada está
  vaciada y en rojo. Modelo chico FP/TP AUC 0,745 contra 0,766 del puntaje del 4m; FN/TN 0,81 contra 0,835 → **no
  hay patrón que agregar**. Las FN no son invisibles (prob. mediana 0,084 contra 0,005 de los CONTINUA) pero se van
  todavía activas (45 transacciones en el trimestre contra 13 de las TP). → Sin cambios; argumento para la defensa.
  Archivos: `auto_research/errores_4m/` (plan, correr.py, conclusiones.md, resultados/).

- **07/12 — Modelo 4m + deuda total** (hilo de variables; pedido de KSZ, "ok probá"; plan `c185efe` fijado antes).
  Idea del análisis de errores: dentro de la lista, estar en rojo separa a las bajas verdaderas de las falsas alarmas
  (AUC 0,66). Una modificación: + deuda_total = rojo del saldo total + saldo Visa + saldo Master, su lag 1 y 2, deltas
  relativos 1 y 2, y deuda ÷ sueldo (608 variables). Juez jul/ago/sep, 10 semillas pareadas, control diferencia 0.
  Δ meseta +1,6 / −0,4 / +1,6 → **media +0,93 M: empate** (pierde agosto); Δ a 3.900 +2,93 M; Δ AUC +0,0001.
  → Se mantiene el 4m. Archivos: `auto_research/deuda_total_4m/`.

- **07/12 — Modelo 4m + proporción de deuda ("saldo sobre deuda")** (hilo de variables; idea de KSZ; plan `2253a37`
  fijado antes). prop_deuda = deuda ÷ (plata + deuda), con plata = caja de ahorro + dólares + cuenta corriente
  positiva y deuda = cuenta corriente en rojo + saldos Visa y Master; más lag 1 y 2 y deltas absolutos 1 y 2 (607
  variables). Sola separa mucho en 201906 (mediana 0,98 BAJA+2 contra 0,33 CONTINUA). Juez jul/ago/sep, 10 semillas
  pareadas, control diferencia 0. Δ meseta −0,9 / +0,1 / +0,4 → **media −0,12 M: empate**; Δ a 3.900 −0,37 M;
  Δ AUC −0,0002. → Se mantiene el 4m. Con la deuda total (+0,93 M), la idea "deuda" queda cerrada.
  Archivos: `auto_research/saldo_deuda_4m/`.

- **07/12 — Modelo 4m + deuda por transacción** (hilo de variables; idea de KSZ, "deuda con trx"; plan `f4003d1`
  fijado antes). deuda_trx = (cuenta corriente en rojo + saldos Visa y Master) ÷ (ctrx_quarter + 1), lag 1 y 2,
  deltas relativos 1 y 2 (607 variables). En el borde de la lista separa casi igual que la deuda sola (0,673 contra
  0,669): bajas atrapadas y falsas alarmas tienen las mismas transacciones (13 contra 12). Juez jul/ago/sep, control
  diferencia 0. Δ meseta −0,8 / +1,5 / −0,6 → **media +0,01 M: empate**; Δ a 3.900 +3,30 M (gana los 3 meses a N
  fijo, pero la regla va por meseta). → Se mantiene el 4m. Con deuda total y proporción de deuda, tres empates:
  la idea "deuda" queda cerrada. Aparte: 85 % de las TP y 71 % de las FP están en rojo, contra 44 % de los
  CONTINUA fuera (`errores_4m/deuda_lista.py`). Archivos: `auto_research/deuda_trx_4m/`.

- **07/12 — Deuda menos cuenta corriente: CANCELADA antes de tener resultado** (idea de KSZ; plan `d406c4d`).
  Tarjetas − cuenta corriente con signo, más lags y deltas. El control en 201906 mostró que ordena casi igual que
  `Visa_msaldototal` (Spearman 0,90), que el modelo ya tiene; KSZ la canceló ("entonces no"). Sin resultado.
  Archivos: `auto_research/deuda_menos_cc_4m/` (plan y script).

- **07/12 — Regresión logística sola y mezclada con el 4m** (pedido de KSZ). Logística L2 con las 50 variables más
  importantes del 4m por ventana (imputación + indicador de vacío, recorte 1–99, log con signo en montos,
  estandarizado; C por validación interna). Sola: **descartado** (−53,2 M, AUC −0,031). Mezcla por rangos 90/10:
  **descartado** (−5,5 M, pierde los 3 meses); 80/20: **descartado** (−9,3 M). Solapamiento de listas 64–65 %; la
  logística atrapa ~20 BAJA+2 que el 4m no ve contra ~65 al revés. Leverage sin clientes dominantes; el 1 % de mayor
  Cook concentra el 91,6 % de la influencia y son 84,5 % bajas. Decisión: se mantiene el 4m; la idea de ensamble con un
  modelo lineal queda cerrada. Archivo: `auto_research/logistica_4m/`.

- **07/12 — Receta con hiperparámetros de Jaqui y ventana de 6 meses contra el 4m** (pedido de KSZ, para decidir si
  probarla en la VM). 252 hojas, 1.054 árboles, train 201901–05/06. Juez: −2,7 / −16,6 / −6,5 M → **media −8,6 M,
  descartado** (a 4.100: −9,5 M). Tarda 25,5 min por mes en la PC (10 semillas, sin sombra): no entra en 15.
  Decisión: no se lleva a la VM; sigue el 4m. Archivo: `auto_research/jaqui_v6_4m/`.

- **07/12 — Tickets, rojo ÷ deuda y tarjeta ÷ límite sobre el 4m** (ideas de KSZ). Tickets de 20 productos (monto ÷
  cantidad): **empate** +0,56 M. Rojo ÷ deuda total con lags y diferencias: **empate** +0,29 M. Saldo y consumo ÷
  límite (Visa y Master, con lags y diferencias): **empate** +0,30 M. Se mantiene el 4m. Archivos:
  `auto_research/ticket_rojo_4m/`, `auto_research/limite_4m/`.
- **07/12 — Shock de actividad (descriptivo, exploratorio)** (pregunta de KSZ: ¿la devaluación cambió la actividad?).
  En agosto 2019 los que se quedan casi no cambian (solo el saldo en dólares); en la cuarentena 2020 sí (cajas 25 % →
  3,5 %, cajeros 45 % → 32 %, más transferencias y venta de dólares). Idea abierta: delta del cliente − delta mediano
  del mes, pensada para 2020. Archivo: `exploratorio_2020/shock_actividad/resultados.md`.

- **07/12 — Rojo ÷ deuda y tarjeta ÷ límite en 2020: cancelada** por KSZ a los pocos segundos ("igual es trampa,
  debería descartarlas y ya"): empataron en el juez de 2019 y 2020 no las puede rescatar. Sin resultado. Script en
  `exploratorio_2020/rojo_limite_2020/` por si se retoma.

- **07/12 — Rotas en el pipeline: por ahora sigue la regla de Jaqui** (hilo "Pipeline rotas"; KSZ: "por ahora quedamos
  con regla de jaqui en pipeline, pero necesito probar cosas"). Detector de Jaqui (un solo valor para todos) y su
  reparación (mes anterior sin tope) en S1, S2 y sombra; R1 sigue en puntos a revisar. Tope de 4 meses de R1: KSZ
  "tope descartado" como tema (nunca se activó en 2020). Aclarado: R1 no marca todo lo que marca Jaqui (una variable
  rota a un valor constante ≠ 0 no la ve); cada detector ve algo que el otro no.
- **07/12 — Punto ciego del detector R1 (descriptivo, 2019)** (pedido de KSZ; plan `31b70e3` fijado antes). Variables
  con nivel normal < 1.000 clientes con valor ≠ 0 (últimos 6 meses, 201904–09), que R1 nunca puede marcar, y su gain en
  el 4m congelado (10 semillas). **20 variables, 5,4 % del gain** → por la regla (≥ 1 %) R1 solo no alcanza.
  Candidatas: **Visa_Finiciomora** (2,5 %, puesto 11), **Visa_status** (1,7 %, 16), **Master_Finiciomora** (0,4 %, 49);
  cerca Master_status y Master_delinquency. Son mora y estado de tarjetas: el 0 es un código (Visa_status 0 = abierta,
  96 %), así que "% ≠ 0" no sirve para ellas. Cambio declarado tras la primera pasada: el nivel con 9 meses daba por
  ciegas a transferencias recibidas y mobile app (≈0 hasta 201905–06, > 50 % después), que R1 sí ve. Opciones para
  KSZ: unir detectores (R1 o Jaqui), "% no vacío" para variables código, o dejarlo como riesgo. Archivos:
  `auto_research/punto_ciego_r1/` (plan, correr.py, resultado.csv, conclusiones.md, log).
  Lista congelada de 21 (las 20 + Visa_delinquency, del borde, sumada por KSZ): `lista_punto_ciego.txt`.
- **07/12 — Modelo 4m sin las 21 del punto ciego** (idea de KSZ: si llegan rotas, sacarlas del entrenamiento en vez
  de repararlas; esta prueba es el peor caso, no tenerlas nunca; plan `2bed7f2` fijado antes). Juez jul/ago/sep,
  10 semillas pareadas, control diferencia 0. Δ meseta −4,6 / −9,3 / −8,0 → **media −7,30 M: descartado** (pierde los
  3 meses); Δ top-5000 −6,3; Δ AUC −0,0016 (más de 2 desvíos en ago y sep). → Las 21 aportan (mora y estado de
  tarjetas) y nada las sustituye: no se sacan; sigue reparar con la regla de Jaqui (las cubre si llegan con un solo
  valor). Pendiente opcional: reparar vs sacar solo el mes roto, con rotura inducida. Archivos:
  `auto_research/sin_punto_ciego_4m/` (plan con resultado, correr.py, resultado.json, log).
- **07/12 — Rotura del 50 % y regla de KSZ** (diseño de KSZ; plan `ee8306a` fijado antes). Las 43 variables de
  202006 (2020 solo para elegirlas, declarado) rotas en el 50 % de los clientes, con 0 o vacío, 1 mes (m) o 2 seguidos
  (m−1 y m), en jul/ago/sep 2019; 4m entrenado una vez, 10 semillas. **Regla de KSZ:** solo variables con ≥ 80 % de
  clientes con valor (12 de las 43, ~25 % del gain); rota si la cobertura cae a < 60 % de lo normal (en 2019 se mueven
  < 1 punto por mes); se reparan solo los clientes sin valor que el mes anterior tenían valor. Control: el primer
  intento frenó (julio 0,27; faltaba cargar 201904 para R1); corregido, diferencia 0. **Daño sin arreglar:** −18,5 /
  −22,6 M (0; 1 mes / 2 seguidos) y −13,1 / −15,7 M (vacío). **Regla vs sin arreglar:** +11,6 (mantenido) / +11,6
  (pierde septiembre por 2,4: no pasa) / +4,8 (mantenido) / +4,8 (mantenido); recupera 63 / 51 / 37 / 31 % del daño.
  → La regla de KSZ conviene; el pipeline no se toca todavía (decisión de KSZ). Archivos: `auto_research/rotura_50_4m/`.
- **07/12 — Lecturas cortas (pedido de KSZ):** `numero_de_cliente` **no** entra a ningún modelo del pipeline (4m: 602
  variables; sombra: 760; tampoco foto_mes ni clase). Clientes con ≤ 3 meses de antigüedad en 2019: 0,3–0,9 % por mes
  (373–1.258), 1 a 7 BAJA+2 por mes, tasa parecida al resto (0,1–1,0 % contra 0,4–0,6 %) → sacarlos no cambiaría nada.
  Tabla: `auto_research/rotura_50_4m/clientes_nuevos_2019.csv`.
- **07/12 — Primera VM en Google Cloud: tiempo de la receta de Jaqui con 8 meses** (hilo de la VM; pedido de KSZ).
  VM desde la plantilla de la cátedra `to-096ram-12vcpu` (e2, 12 vCPU, 92 GB, spot; Jupyter en `IP:8888`, guía
  GoogleCloud_UBA2026.pdf pág. 17–25). Receta del 4m con hiperparámetros de Jaqui (252 hojas, 1.054 árboles), train
  201901–08 (1,02 M filas), 10 semillas, sin sombra; solo tiempo. Variables 17 s y dataset 9 s (PC); **171 s por
  semilla en la VM (167–173), 10 semillas 28,5 min**. Un mes ≈ 1 min fijo + 2,85 min por semilla: 4 semillas ≈ 12,5 min
  (justo), 5 ya no entran, y no queda lugar para la segunda estrategia. → **No conviene: sigue el 4m** (KSZ: no ve
  diferencia de ganancia con el 4m hasta abril 2020). Comparación en la PC salteada. El 4m (vigente) sigue sin medir en
  la VM. Regla de KSZ: lo de la VM va aparte, en `vm_nube/` (datos en `C:/Users/keila/datos/vm_nube_*`).
  Archivos: `vm_nube/jaqui_8m/` (resultado.md, log_vm.txt, scripts).

### 08/12 — Prueba de caos del pipeline con julio 2020 defectuoso

- **08/12 — Prueba de caos: 31 julios "algo mal"** (hilo "Probar el pipeline con julio defectuoso"; pedido de KSZ
  del 07/12, eligió las 27 ★ de 65, más 4 extra: foto_mes `202007.0` y `2020-07`, sin referencia de calidad, y sin
  referencia + `ctrx_quarter` vacía). Plan, predicciones y criterios en `a7c2d9c`. Una falla por archivo sobre el
  202007 real sin clase, en una copia aislada del almacén (estado de junio, `datos/pipeline/caos/`); el pipeline real
  no se tocó. Control: el julio sano en la copia da **exactamente** la lista real de julio (100 %, ruido 0).
  Resultado: **se frena en 8** (separador `;`, sin encabezado, una fila con un campo de más, archivo cortado, `.gz`
  sin ninguna alerta, junio reenviado, foto_mes 202006 y `2020-07`); todos son frenos de Jaqui que no cambiamos, y
  dos (fila mal formada, archivo cortado) son un error de lectura, no un freno pensado. **Silenciosos en 11**: la
  lista cambia sin alerta grave (ids renumerados 0 % en común, datos corridos 16 %, mitad de clientes 31 %, montos
  ÷ 1.000 34 %, 10× filas 47 %, vacíos en las top 74 %, foto_mes vacío 79 %, columnas intercambiadas 92 %,
  Visa_status recodificada 93 %, coma decimal 93 %, rotura sin referencia 92 %); los que cambian la población además
  contaminan la ganancia medida de mayo (241 M → hasta 4.039 M). **Bien en 11** (ids repetidos, columna faltante o
  vacía reparada con R1 al 95,8 %, clase que sobra, BOM, `.0`, `Inf`, corte y relanzamiento). 10× filas entra en
  15 min (salida a los 9,7). Ganancia exploratoria (clase real de julio del crudo): romper `ctrx_quarter` no la baja
  (real 190,9 M; reparada 197,5; sin detectar 193,1: ruido de 2–6 BAJA+2). → **Decisión de KSZ:** volver a frenar si
  falta la referencia de calidad (sin ella no se detectan ni reparan rotas). Arreglos A (no frenar por formato),
  B (alertas de cantidad de clientes, % que estaban el mes anterior, escala de montos, estabilidad por cliente) y
  C (menores) propuestos, **pendientes de OK de KSZ**; el pipeline no se tocó.
  Archivos: `pipeline_caos/` (RESULTADOS.md, cambios_propuestos.md, plan.md, caos.py, ganancia_exploratoria.py,
  resultados.jsonl).
- **08/12 — Lecturas exploratorias de 2020 (clase real del crudo; no deciden nada):** julio 2020 con S1 a 4.100 =
  190,8 M (33 % del máximo de 580 M; óptimo exacto 4.636 → 197,0; meseta 192,9): el corte no es el problema. Junio:
  S1 274,4 M (42 %), S2 264,6, S3 255,8. Julio cae para los tres modelos (S2 congelada 29 %; AUC 0,915 contra
  0,93–0,94), así que es el mes y no el reentreno; las 113 BAJA+2 que S1 deja debajo del puesto 20.000 son clientes
  activos y estables (sin caída desde mayo), sin sueldo en el banco: no hay señal que el modelo pueda ver.
  **Corte con dos meses de atraso** (N óptimo de M−2) contra fijo, con las listas guardadas del ensayo 2020 (modelo
  73), marzo–septiembre: fijo 4.100 1.240,2 M; fijo 3.900 1.255,7; atraso pico 1.186,1; atraso meseta 1.185,3; techo
  1.289,8. El atraso pierde sobre todo en abril (copia el N de febrero, cuarentena: −47 M) y sin abril igual pierde
  (−7 M). → Sigue el N fijo (sin cambios). Cálculos en el hilo; sin archivos nuevos.

- **09/12 — Saldo de tarjeta + dólares vendidos en las bajas perdidas (descriptivo)** (hipótesis de KSZ: en las
  perdidas sube con los meses). Grupos del análisis de errores del 4m, jul/ago/sep 2019, k = −6..0. Mediana entre los
  que tienen: perdidas 11.473 → 8.977 (−22 %), CONTINUA fuera 14.795 → 17.025 (+15 %); por cliente, en las perdidas
  sube el 43 % y baja el 39 %. Los dólares vendidos son chicos al lado de la tarjeta. **No se confirma: descartada,
  sin prueba contra el 4m.** Archivo: `auto_research/errores_4m/conclusiones.md`.

- **09/12, 11:15–15:30 — Cinco pedidos de KSZ (+ 6 y 7) contra el modelo 4m + R1** (hilo "Probar dólares,
  hiperparámetros, recencia y RF"; plan y regla `55ae2fb`, `9ba8954`, `9f5746e`; juez jul/ago/sep, 10 semillas,
  control diferencia 0; en serie). Δ meseta media: **dólar blue de fin de mes −10,5 M (descartado;** agosto −20,9,
  el salto de las PASO hace que todos parezcan "caer" en dólares); recencia × 0,8 −0,7 y × 0,9 −0,3 (empate; con el
  73, × 0,8 había dado −2,27, descartado, no empate); **canaritos (selección) −5,8 y −11,5 M (descartados)**, 41–69
  variables quedan; RF por permutación −0,9 (empate, con 313–335 variables: palanca de tiempo, no de ganancia);
  **dart −4,9 (descartado,** 6,5 veces más lento); Optuna de 10 dimensiones (5 del 4m + λ1, λ2, min_gain,
  min_sum_hessian, max_delta_step, buscadas juntas por las interacciones) +0,7 (empate; cambió min_data 183 → ~80
  por λ2 ~0,2 y min_gain ~0,3; max_delta_step apagado); + percentil del mes sin sacar el nominal −0,1 (empate);
  + delta en log de los montos −0,1 (empate; su +7,0 M a 3.900 es ruido de un punto: a 4.100 da +2,2 / −1,1 / +7,7).
  Ninguna DUDOSA. → **Nada se mantiene; el modelo 4m y el pipeline siguen igual.** Canaritos de clase (zLightGBM,
  que frena el árbol al elegir un canarito) no se probó: es un LightGBM modificado que hay que compilar; posible en
  la VM, decide KSZ. Revisión sin correr (pedido 4): ~20 pruebas subieron el AUC sin subir la ganancia, casi todas
  de "más historia" (más meses, tendencias, ventana larga); el AUC mide todo el orden y la ganancia solo los
  primeros ~4.100 (`revision_auc.md`). Montecarlo: hoy no se usa; propuesto un bootstrap de clientes sobre jul–sep
  para medir el ruido del mes (no corrido). Regla nueva de KSZ: no instalar ni actualizar librerías sin permiso.
  Archivos: `auto_research/cinco_pruebas/` (`decisiones.md`, `plan.md`, `resultado.json`, `revision_auc.md`).

- **09/12, 13:17–14:11 — Percentil del mes agregado al nominal, en 2020 (exploratorio)** (hilo "Probar percentil
  agregado en 2020"; plan y regla `73cec1a`). Prueba 6 de la tanda de hoy llevada a 202001–07: modelo 4m + R1 +
  73 columnas `_pct`, reentrenado mes a mes (ventana 4, 10 semillas), contra la misma receta sin las columnas
  (referencia pareada: ene–abr guardada, may–jul calculada; control abril diferencia 1e-16). Regla: gana con media
  ≥ +2,7 M por mes a 4.100 y ≥ 5 de 7 meses. Resultado a 4.100 (ref / percentil, M): ene 261,3 / 265,7; feb 30,3 /
  28,1; mar 163,4 / 162,3; abr 186,5 / 187,6; may 249,2 / 247,0; jun 276,7 / 276,7; jul 193,1 / 193,1. **Media
  +0,00 M por mes, gana 2 de 7 → no gana (empate exacto en la suma, 1.360,2 M los dos).** En el máximo de la curva
  −0,3 M por mes. Dato aparte: el S1 del pipeline suma 1.345,9 M en esos meses (−14 M contra la misma receta
  corrida con el código de las pruebas, casi todo en mayo, −7,7 M): no es bit a bit la misma receta. → Confirma el
  empate de 2019: el percentil no entra; pipeline y `MODELO_VIGENTE` sin cambios. ~5,1 min por mes con percentil
  (4,5 sin). Archivos: `exploratorio_2020/percentil_2020/` (`plan.md`, `resultados.csv`, `log.txt`).

- **10/12 — El pipeline actual pasa a llamarse `pipeline_0` (respaldo)** (hilo "Renombrar el pipeline actual a
  pipeline viejo"). KSZ arranca un pipeline nuevo que se va a llamar `pipeline` y quiere conservar el actual por las
  dudas. Código `py\pipeline` → `py\pipeline_0` (con `git mv`; `input\` y `output\` viajan adentro, sin cambiar de
  nombre); almacén `C:\Users\keila\datos\pipeline` → `C:\Users\keila\datos\pipeline_0`; `config/pc_ksz.json` apunta
  a `datos/pipeline_0/store` (la base no guarda rutas absolutas, se revisó). Machete del README actualizado (solo
  cambia la carpeta: `cd py\pipeline_0`, mismo comando con `--config`). Se actualizaron las rutas en 5 scripts de
  pruebas cerradas (`auto_research/oct2019_offrecord`, `auto_research/punto_ciego_r1`,
  `exploratorio_2020/percentil_2020`, `pipeline_caos`); sus `.md` quedan como historia. Comprobado: el tablero
  levantado desde `pipeline_0` muestra 202001–202007 procesados. → El nombre `pipeline` (en `py` y en `datos`) queda
  libre para el nuevo. Nada borrado.

- **10/12 — Pipeline de Jaqui traído a la PC como `pipeline_1`; no entra en 15 min con nuestra PC** (mismo hilo).
  Origen: repo `JaquelineGirabel/dmeyf2026_original`, rama `feature/pipeline_final`, carpeta `pipeline_c2` (sin
  julio 2020: lo carga KSZ). Código en `py\pipeline_1` (arreglo nuestro para Windows en `config/logs.py`: sin
  `resource`, memoria con psutil, salida UTF-8); almacén `C:\Users\keila\datos\pipeline_1\store` (base de Jaqui
  + `setup` con nuestro crudo, porque su `.gitignore` deja afuera los parquet). Se corre con
  `--config config/pc_ksz.json`. Medido en `train`: sus variables (dos recetas con percentiles del mes en DuckDB)
  tardan ≈ 12–15 min por mes de 2019 con el límite de 6 GB (DuckDB escribe a disco, hasta 15 GB temporales) y
  ≈ 5–10 min con 8 GB (`PIPELINE_DUCKDB_MEMORY_LIMIT=8GB`), ANTES de entrenar. En la Mac de Jaqui un mes de 2020
  tardó 18–28 min. → Decisión de KSZ: no usarlo tal cual; armar `py\pipeline` = el de Jaqui con nuestra receta
  4m (variables r4m y sombra del `pipeline_0`, 23 s por mes), nuestras estrategias (principal 4m, congelada como
  respaldo, sombra) y corte por porcentaje de cartera. Corte calculado con las curvas 2019 del 4m
  (`auto_research/n_fijo_4m/curvas_2019.csv`, jul–sep, mismo método que el 4.100): máximo en 3,12 %, plano
  (< 1 M de la suma) entre 2,98 y 3,31 %; el 3,4 % de Jaqui pierde 1,7 M. Plan B para la clase del 10/12:
  `pipeline_0`. La adaptación sigue en un hilo nuevo.
- **10/12, 01:00–03:27 — Pipeline nuevo `py\pipeline` armado y ensayado en 202001–202006** (hilo "Pipeline nuevo").
  Estructura de Jaqui (`pipeline_1`: chequeos, orquestador, tablero, deshacer, respaldo por tiempo) con lo nuestro:
  variables r4m y sombra de `pipeline_0` (sin DuckDB), reparación de rotas R1, peso 2 a BAJA+2, semillas fijas.
  Estrategias (decisión de KSZ): **S1 · Principal** (4m, reentrena con M−5..M−2, 10 semillas), **S2 · Congelada**
  (misma receta, entrenada una vez con 201906–09; respaldo), **S3 · Sombra** (montos ÷ mediana del mes,
  hiperparámetros de `sombra_optuna_4m`, hasta 8 semillas con freno a 14,5 min). Corte 3,1 % para las tres. Regla
  de los 5 M de Jaqui activa (S3 retadora; se apaga con `challenger=''`). Sin control de salida ni alarma de corte;
  rotura parcial y aviso del 50 % quedan para después (decisiones de KSZ). Código de Jaqui sin uso, borrado de esta
  copia (sigue en `pipeline_1`). Tablero y README adaptados, con machete en PowerShell. Almacén
  `C:\Users\keila\datos\pipeline\store`; se corre con `--config config\pc_ksz.json`. Ensayo sin supervisión con
  `tools/ensayo_2020.py`: setup 1,2 min, train 20,8 min. **Control:** ganancia real al 3,1 % de la S1 idéntica a
  `pipeline_0` en todos los meses medidos (201911 385,5; 201912 304,5; 202001 258,7; 202002 20,6; 202003 159,6;
  202004 183,3 M) → el código nuevo reproduce la receta. S2 / S3 (M): 385,5 / 369,0; 300,1 / 297,9; 264,2 / 257,6;
  17,3 / 20,6; 157,4 / 158,5; 169,0 / 171,2. Suma 201911–202004: S1 1.312,2; S2 1.293,5; S3 1.274,8. **Tiempos:**
  salida a los 6,5–6,7 min y mes completo 12,6–12,9 min en los 6 meses (S1 10 semillas ≈ 355 s; S3 8 semillas
  ≈ 345 s); ningún mes pasó de 15 min, sin respaldo usado. 202006: aviso grave de 47 variables rotas (reparadas).
  → Listo para la clase con `py\pipeline`; `pipeline_0` queda de plan B. Commit de este registro.

---

## 5. Plantilla para nuevas entradas

Agregar al final de la sección 4, bajo el día que corresponda:

```
- **DD/MM — Título corto** (hilo "…" si aplica): qué se probó, contra qué y con qué regla (plan en commit
  `xxxxxxx`). Resultado: números clave (Δ M, meses). → Decisión: qué se hace y quién decidió.
  Archivos: `carpeta/archivo.md`. Commit del resultado: `yyyyyyy`.
```

Si cambia el modelo vigente, un pendiente o una preferencia de KSZ, actualizar también las secciones 1, 2 o 3.
