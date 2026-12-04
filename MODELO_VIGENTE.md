# Modelo vigente (ficha corta, leer esto primero)

Actualizada: 04/12/2026. Si cambia el modelo, el corte o la regla, se actualiza esta ficha (y se anota en `HISTORIAL.md`).

**Principal: 73 + R1** (iteración 69 con 400 árboles).
- LightGBM `binary`, 400 árboles, 10 semillas (100–109), predicción = promedio de las semillas.
- Hiperparámetros (`auto_research/iteraciones/007/hiperparametros.json`): num_leaves 122, learning_rate 0,0101,
  min_data_in_leaf 138, feature_fraction 0,463, bagging_fraction 0,732, bagging_freq 1, deterministic.
- Undersampling por árbol r = 0,1: `pos_bagging_fraction` = 0,732, `neg_bagging_fraction` = 0,732 × 0,1.
- Positivas = BAJA+1 y BAJA+2; peso 2 a BAJA+2. Ventana móvil de 4 meses de train, hasta m−2.
- 602 variables: 152 originales + lag 1 y 2 + deltas 1 y 2 **relativos** solo de los montos (`armar_variables`
  en `auto_research/iteraciones/073/script.py`).
- R1: detector de variables rotas por perfil + reparación con el valor del mes anterior del mismo cliente
  (hasta 4 meses encadenados), antes de lags y deltas (`ensayo_2020/rotas.py`).

**Sombra** (siempre corre, su lista no se entrega): baseline (it. 0, `auto_research/baseline_ksz.py`) + R1 +
montos ÷ mediana del mes, mismas 10 semillas.

**Script mensual:** `ensayo_2020/correr_ensayo.py` (~9 min por mes en la PC de KSZ; límite 15 min, que decide).
Orden: (1) leer el mes, R1, lags y deltas una vez; (2) principal → guarda la lista; (3) sombra → reporte.
Plan B si se pasa de tiempo: modelo guardado del mes anterior.

**Corte:** hoy 5.000 envíos el primer mes y después el N óptimo de la última lista medida. **Pendiente de KSZ:**
fijo 3.900 (la evidencia lo favorece) y ensamble rodante (empate +0,2 M).

**Juez para probar cambios** (una hipótesis por vez contra 73 + R1, regla fijada y commiteada antes):
julio (train 201902–05), agosto y septiembre 2019 (train 201903–06), 10 semillas pareadas.
Mantenido = gana los 3 meses y la media ≥ +1,9 M; empate = |media| < 1,9 M; descartado = lo demás.
Predicciones del vigente ya guardadas: `C:/Users/keila/datos/tanda_seis/vigente` (no reentrenar).
Plantilla de prueba de variables nuevas: `auto_research/tendencia/correr.py`. **Octubre 2019 no se mira.**
**Métricas estándar del reporte** (informan, no cambian la regla; `auto_research/tendencia/metricas.py`):
Δ meseta y Δ corte 3.900 por mes, ganancia como % de la máxima posible, peor mes, AUC, precisión y recall en la
lista de 3.900, BAJA+2 del mes. Si el resultado queda dudoso, se analiza con KSZ antes de decidir.
Última prueba: tendencia de 9 variables (04/12) → descartada (−2,3 M).
Corte proporcional a las bajas esperadas (04/12) → empate en 2019 (−1,1 M), −20 M en 2020: queda el fijo;
la suma de probabilidades del mes va al reporte como alarma (saltó ×2,6 en 202006 con variables rotas).

Detalle e historia: `HISTORIAL.md` (abrir solo si hace falta algo puntual), `auto_research/receta_pipeline.md`,
`PIPELINE_modelos_resultados_pendientes.md`.
