# Re-chequeos con el modelo 4m: plan y regla (fijados ANTES de correr)

Fecha: 04/12/2026. Pedido de KSZ: con los hiperparámetros buscados con 4 meses, volver a probar las
decisiones que más dependen del tamaño del modelo, para tener certeza de que una prueba funciona o no con el
modelo que de verdad se va a usar. Oficial (2019, juez de siempre). Corre solo si el modelo 4m
(`auto_research/optuna_4meses`) **no** sale "descartado".

## Referencia

**Modelo 4m** = 73 + R1 (602 variables, R1, peso 2 a BAJA+2, r = 0,1, objective binary) con los
hiperparámetros de `optuna_4meses/hiperparametros.json`. 10 semillas 100–109, predicciones guardadas en
`C:/Users/keila/datos/optuna_4meses/modelo_4m`.

**Control de reproducción:** el modelo 4m corrido con este script con la semilla 100 tiene que reproducir la
semilla 100 guardada (diferencia ≤ 1e-9 en julio, agosto y septiembre). Si no, se frena.

## Variantes: una sola modificación cada una contra el modelo 4m

| Variante | Qué cambia | Por qué puede dar distinto que con el 73 |
|---|---|---|
| peso1 | peso 1 a BAJA+2 (en vez de 2) | el peso 2 (it. 69, +3,7 M) pudo compensar que el modelo chico atendía poco a las BAJA+2 |
| ventana6 | train más largo: julio 201901–05 (**5 meses**, el máximo posible en julio), agosto/septiembre 201901–06 (6) | con el modelo chico, 6 meses perdió contra 4; un modelo más grande puede aprovechar más datos |
| lag3 | + lag 3 de todas las variables | empató sobre el 69 (+0,3 M) y había ganado sobre la 7; un modelo más grande puede usarlo mejor |
| tendencia | + 27 columnas de tendencia de 4 meses (pendiente, CV y meses en baja de 9 variables principales; `auto_research/tendencia`, 04/12) | perdió por poco con el 73 |
| deltas_todas | + deltas absolutos 1 y 2 de las variables que no son montos (montos siguen relativos) = configuración de la it. 21; así hay deltas de todas las variables, como en la receta de Jaqui | la it. 49 los sacó con el modelo chico (+3,1 M); con más capacidad pueden servir |

Limitaciones propias de cada una:
- ventana6: 201901 no tiene lags/deltas (201812 no existe) y 201902 no tiene lag 2. Con 5–6 meses, entre 1/6 y
  1/5 del train tiene la historia incompleta. Es el máximo que permite 2019.
- lag3 y tendencia cargan un mes más de historia (m−3). R1 puede reparar una rota del mes más viejo cargado
  con un dato que antes no estaba en memoria. Es un efecto chico y propio de usar más historia.

## Juez y regla (la vigente, sin cambios)

Julio (train 201902–05) y agosto/septiembre (train 201903–06), salvo ventana6. 10 semillas pareadas.
Δ = ganancia meseta de la variante − la del modelo 4m (`tanda_seis.juzgar`):
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M (y top-5000 ≥ −5).
- **Descartado:** lo demás.

Cada variante se juzga **sola** contra el modelo 4m. No se combinan acá: si más de una queda mantenida, la
combinación es otra prueba, con su propio plan.

**Métricas que no deciden** (pedido de KSZ): por mes y en promedio, Δ meseta, Δ a 3.900, Δ ganancia máxima de
la curva, % de la máxima, recall/precisión a 3.900, BAJA+2 del mes, AUC de cada lado y Δ AUC pareado por
semilla (media y desvío entre las 10 semillas).
**DUDOSO, revisar con KSZ:** no queda mantenida pero en los 3 meses el Δ AUC es mayor que 2 × el desvío entre
semillas del Δ AUC pareado.

## Autocrítica

- Son 5 pruebas contra el mismo juez. Con 5 intentos, que alguna pase por suerte no es despreciable
  (maldición del ganador). La regla exige ganar los 3 meses, lo que ayuda, pero un "mantenido" con media
  apenas por encima de 1,9 M merece confirmación (por ejemplo en octubre, cuando se decida mirarlo).
- Si el modelo 4m empata con el 73 (no gana), estos re-chequeos igual informan si las decisiones dependen del
  tamaño del modelo, pero el modelo vigente sigue siendo el 73.
- No se re-chequean R1, el corte de 3.900, r = 0,1 ni el percentil: dependen de los datos más que del tamaño del
  modelo, o perdieron por mucho.

## Tiempo estimado

Control ~5–10 min; cada variante 30–90 min según el tamaño del modelo 4m. Total, 3–7 h. Corre de noche, en
serie, en la cola `auto_research/optuna_4meses/cola.sh`.

## Corrección de código (05/12, antes de mirar resultados de las variantes)

La primera corrida (log `log_corrida1.txt`) tenía dos errores, ninguno en la regla ni en las predicciones:
1. `informe` juzgaba la decisión contra el **73** guardado (`tanda_seis.juzgar` está fijo al vigente) y no
   contra el **modelo 4m**. Ahora usa `juzgar_contra` (misma lógica, con la referencia que corresponde).
   Verificado: con referencia = 73 reproduce exacto el resultado de `optuna_4meses`.
   El resultado mal calculado quedó en `resultado_contra_73_invalido.json`, que no se usa.
2. El print con "Δ" rompía en Windows al escribir el log. Se cortó después de guardar las predicciones de peso1.

Las predicciones ya guardadas (control y peso1) son válidas y se reusan. La cola sigue: el re-chequeo se
retoma después de 3a/3b.
