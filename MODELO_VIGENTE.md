# Modelo vigente (ficha corta, leer esto primero)

Actualizada: 05/12/2026. Si cambia el modelo, el corte o la regla, se actualiza esta ficha (y se anota en `HISTORIAL.md`).

**Principal: modelo 4m** (= receta del 73 + R1 con hiperparámetros buscados con 4 meses). Decisión de KSZ, 05/12:
empató con el 73 en el juez (−0,55 M, `auto_research/optuna_4meses/decisiones.md`) y se adopta por coherencia
(hiperparámetros buscados con la misma ventana y la misma receta que usa el pipeline).
- LightGBM `binary`, **275 árboles**, 10 semillas (100–109), predicción = promedio de las semillas.
- Hiperparámetros (`auto_research/optuna_4meses/hiperparametros.json`): **num_leaves 163, learning_rate 0,0227,
  min_data_in_leaf 183, feature_fraction 0,487, bagging_fraction 0,907**, bagging_freq 1, deterministic.
- Undersampling por árbol r = 0,1: `pos_bagging_fraction` = 0,907, `neg_bagging_fraction` = 0,907 × 0,1.
- Positivas = BAJA+1 y BAJA+2; peso 2 a BAJA+2. Ventana móvil de 4 meses de train, hasta m−2.
- 602 variables: 152 originales + lag 1 y 2 + deltas 1 y 2 **relativos** solo de los montos (`armar_variables`
  en `auto_research/iteraciones/073/script.py`).
- R1: detector de variables rotas por perfil + reparación con el valor del mes anterior del mismo cliente
  (hasta 4 meses encadenados), antes de lags y deltas (`ensayo_2020/rotas.py`).
- **Anterior (referencia): 73 + R1**, igual salvo hiperparámetros (`iteraciones/007`: 122 hojas, lr 0,0101,
  min_data 138, bagging 0,732, 400 árboles; `--principal 073`). Todas las pruebas hasta el 04/12 se hicieron
  con el 73. Los re-chequeos del 05/12 con el modelo 4m (peso, ventana 6, lag 3, tendencia, deltas de todas)
  dieron todos empate: siguen valiendo.

**Sombra** (siempre corre, su lista no se entrega): baseline (it. 0, `auto_research/baseline_ksz.py`) + R1 +
montos ÷ mediana del mes, mismas 10 semillas.

**Script mensual:** `ensayo_2020/correr_ensayo.py` (`--principal 4m`, por defecto). Medido el 05/12 en 202004:
**8,3 min el mes completo** (principal 4,6 min + sombra 3,5 min; antes ~9). Límite 15 min, que decide.
Orden: (1) leer el mes, R1, lags y deltas una vez; (2) principal → guarda la lista; (3) sombra → reporte.
Plan B si se pasa de tiempo: modelo guardado del mes anterior.

**Corte:** hoy 5.000 envíos el primer mes y después el N óptimo de la última lista medida. **Pendiente de KSZ:**
fijo 3.900 (la evidencia lo favorece) y ensamble rodante (empate +0,2 M).

**Juez para probar cambios** (una hipótesis por vez contra el modelo 4m, regla fijada y commiteada antes):
julio (train 201902–05), agosto y septiembre 2019 (train 201903–06), 10 semillas pareadas.
Mantenido = gana los 3 meses y la media ≥ +1,9 M; empate = |media| < 1,9 M; descartado = lo demás.
Predicciones guardadas (no reentrenar): modelo 4m en `C:/Users/keila/datos/optuna_4meses/modelo_4m`; 73 + R1 en
`C:/Users/keila/datos/tanda_seis/vigente`. Código del juez con referencia elegible: `optuna_4meses/correr.informe`.
Plantilla de prueba (una variante contra el modelo 4m): `auto_research/rechequeo_4m/correr.py`. **Octubre 2019 no se mira.**
**Métricas estándar del reporte** (informan, no cambian la regla): Δ meseta y Δ corte 3.900 por mes, Δ ganancia
máxima de la curva, % de la máxima, AUC de cada lado y **Δ AUC pareado por semilla (media y desvío)**, precisión y
recall en la lista de 3.900, BAJA+2 del mes. **DUDOSO** (pedido de KSZ, 04/12): empata o pierde en ganancia pero
el Δ AUC supera 2 desvíos entre semillas en todos los meses del juez → se analiza con KSZ antes de decidir.
Últimas pruebas (05/12): recencia y máximos (20 columnas) → empate en 2019 (+1,55 M, gana los 3 meses) y
−3,0 M por mes en 2020: no entra. Optuna 4 meses → empate (−0,55 M), adoptado por coherencia; re-chequeos con el modelo 4m
(peso 1, ventana 6, lag 3, tendencia, deltas de todas) → todos empate. Antes: tendencia (04/12) descartada (−2,3 M).
Corte proporcional a las bajas esperadas (04/12) → empate en 2019 (−1,1 M), −20 M en 2020: queda el fijo;
la suma de probabilidades del mes va al reporte como alarma (saltó ×2,6 en 202006 con variables rotas).

Detalle e historia: `HISTORIAL.md` (abrir solo si hace falta algo puntual), `auto_research/receta_pipeline.md`,
`PIPELINE_modelos_resultados_pendientes.md`.
