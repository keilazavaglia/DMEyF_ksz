# Tendencia de las variables principales sobre el 73 + R1 (plan fijado el 04/12/2026, ANTES de correr)

Pedido de KSZ (04/12): "probamos incluir tendencia de las principales variables? por ejemplo si bajan mes a mes
la q de trx". KSZ descartó la corrida sobre el baseline: se prueba solo sobre el vigente. **Nada de esto toca el
pipeline**: solo escribe en esta carpeta y en `C:/Users/keila/datos/tendencia`. Octubre (201910) no se predice.

## Hipótesis y mecanismo
Un cliente que se va suele "apagarse" de a poco: menos transacciones, menos consumo, menos saldo, mes a mes.
El 73 ya tiene lag 1 y 2 y deltas relativos de los montos, que captan un cambio reciente, pero un delta no
distingue una caída suave y sostenida de un salto de un solo mes, y para armar una pendiente con lags el árbol
necesita varios cortes combinados. Si se le da la tendencia hecha, la puede usar con un solo corte.
**Hipótesis:** sumar la tendencia de las variables principales mejora la ganancia del 73 + R1.

## Qué cambia (una sola cosa, juzgada como grupo)
El 73 + R1 igual (receta, hiperparámetros, 400 árboles, 10 semillas 100–109, ventanas) **+ 27 columnas**:
3 por cada una de 9 variables, sobre los últimos 4 meses (m−3 … m), después de reparar las rotas con R1.
- `_pend4`: pendiente de la recta ÷ promedio de |valor| (cambio por mes en proporción al nivel; no depende de
  la inflación).
- `_cv4`: coeficiente de variación (desvío ÷ promedio de |valor|).
- `_nbaja`: meses seguidos en baja contando hacia atrás desde m (0 a 3).
- Con menos de 3 meses con dato, pendiente y CV quedan vacías; si los 4 meses son 0, valen 0.

Variables (las de más importancia gain del 73 + R1 que son cantidades o montos continuos): mcaja_ahorro,
ctrx_quarter, mtarjeta_visa_consumo, ctarjeta_visa_transacciones, Visa_mpagospesos, mcuentas_saldo,
mcuenta_corriente, mpayroll, cpayroll_trx. Se saltean Visa_status (código), Visa_Finiciomora (fecha) y
cdescubierto_preacordado (0/1).

## Juez (fijado antes; el mismo de la tanda de seis)
Contra el vigente guardado (`C:/Users/keila/datos/tanda_seis/vigente`, 73 + R1, mismas 10 semillas):
julio (train 201902–05), agosto y septiembre (train 201903–06).
- **mantenido:** gana en los tres meses (ganancia meseta), media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- Por el riesgo de muchas pruebas contra el mismo vigente (HISTORIAL §2.b punto 3): si gana por poco (menos de
  ~2 M), se pide confirmarlo en otro mes antes de adoptarlo.
- Se anotan también: corte fijo 3.900, AUC, importancia de las columnas nuevas y **tiempo extra por mes**
  (cálculo de las columnas y entrenamiento contra los 417 / 456 s del vigente en la tanda de seis).
  Si gana pero el pipeline pasa de 15 min por mes, no entra.

## Limitaciones (dichas antes)
- **Ventana de 4 meses, no de 6:** la historia de 2019 empieza en 201901, así que con 6 meses casi todo el
  train quedaría vacío. En julio, el primer mes de train (201902) tiene solo 2 meses de historia (pendiente y CV
  vacías); 201903 tiene 3. En producción (2020–21) habría historia completa: si la tendencia sirve, una ventana
  más larga podría servir más, pero eso acá no se puede medir.
- Con 4 meses, la pendiente se parece bastante a lo que ya dan lag 1, lag 2 y los deltas; lo nuevo de verdad es
  el mes m−3, el CV y el conteo de meses en baja. Puede dar empate por redundancia.
- 9 variables elegidas por importancia del propio 73: si la señal de tendencia está en otras, no se ve.
- Las 27 columnas cambian el sorteo de `feature_fraction`: aunque las semillas son las mismas, el pareo con el
  vigente no es exacto (pasa igual en todas las pruebas de variables nuevas).

## Alternativas consideradas
1. **Tendencia sobre todas las variables (~150 × 3):** más señal posible, pero mucho más tiempo y ruido; se
   descarta para esta primera prueba.
2. **Probarla sobre el baseline sin nada:** la descartó KSZ; además lo que importa es si suma sobre lo vigente.
3. **Una columna por vez (solo pendiente, solo CV, solo meses en baja):** tres corridas; se haría solo si el
   grupo gana, para saber cuál aporta.

## Autocrítica
La versión de 4 meses es la única posible con 2019 y es la más redundante con lo que el 73 ya tiene: un empate no
prueba que la tendencia no sirva, prueba que con 4 meses no suma sobre lags y deltas. Elegir las 9 variables con
la importancia del vigente favorece variables que el modelo ya usa bien.

## Cómo se corre
`.venv/Scripts/python.exe -u auto_research/tendencia/correr.py` (desde `py`). Dos entrenamientos (julio y
agosto-septiembre), ~16–20 min en total. Resultado en `resultado.json` y `tiempo_importancia_*.json`.
