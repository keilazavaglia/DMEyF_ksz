# Recencia y máximos en 2020 — plan y regla (EXPLORATORIO, fijados antes de correr)

Fecha: 05/12/2026. Pedido de KSZ: "¿podés ver cómo da en 2020?". Complemento de la prueba oficial
`auto_research/recencia_maximos` (2019). **No decide nada**: 2020 es "medio trampa" (ya miramos esos meses
muchas veces); informa, y KSZ decide qué pasa al pipeline.

## Por qué vale la pena

La limitación principal de la prueba de 2019 es la historia corta: los meses de train tienen entre 2 y 5 meses
de historia en vez de 6. En 2020 todos los meses de train (201908 en adelante) tienen los 6. Si en 2019 empata
y en 2020 gana claro, la historia corta es la explicación probable; si empata en los dos, la idea no aporta.

## Diseño

- **Referencia:** modelo 4m, ventana de 4 meses, 10 semillas, 202001–04, predicciones ya guardadas
  (`C:/Users/keila/datos/optuna_largo/2020/modelo_4m_v4`, del 05/12).
- **Nuevo:** lo mismo + las 20 columnas (mismas funciones que la prueba de 2019). Una sola modificación.
- Mismas semillas 100–109, R1, clase por presencia (verificada contra el oráculo), corte 3.900.

## Regla (la del 2 × 2 de 2020, la misma que se usó con 3a/3b)

**Gana** si la media por mes a 3.900 es ≥ +2,7 M y gana ≥ 3 de los 4 meses. Si no, **no gana**.
Se informan también la ganancia máxima de la curva, el % de clientes del máximo y el AUC por mes.

## Limitaciones

- Solo hay predicción promediada de la referencia (no por semilla): no hay Δ AUC pareado ni desvío entre
  semillas.
- Sin control de reproducción propio (costaría otra corrida de ~20 min): el código de las 602 variables, R1 y
  el entrenamiento es el de `comparacion_jaqui/correr_r1.predecir`, que reprodujo el pipeline con diferencia
  1e-16 el 05/12; acá solo se agregan columnas y se cargan 3 meses más de historia.
- 202002 tiene pocas BAJA+2 (213): un mes muy ruidoso.

## Tiempo

~5 min por mes (la referencia tardó 4,3 min de entrenamiento por mes) → **~20–25 min** los 4 meses. Corre
después de la prueba de 2019, nunca al mismo tiempo.
