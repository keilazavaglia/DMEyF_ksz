# Corte proporcional a las bajas esperadas (plan fijado el 04/12/2026, ANTES de correr)

Pedido de KSZ (04/12): "el tema del corte es que subamos si vemos más bajas". Aprobado por KSZ como prueba barata.
No toca el pipeline. Octubre no se mira.

## Hipótesis y mecanismo
El corte fijo 3.900 manda la misma cantidad de estímulos aunque el mes traiga más o menos bajas. Si el modelo
espera más bajas (la suma de sus probabilidades sube), conviene mandar más; si espera menos, menos.
**Regla probada:** corte_m = 3.900 × S(m) ÷ S_train, con S = suma de probabilidades del 73 + R1 en el mes y
S_train = promedio de S en los meses de train del mismo modelo (lo que el pipeline tiene al predecir).

## Juez (2019, la regla de siempre, contra el corte fijo 3.900 con las MISMAS predicciones)
Julio, agosto y septiembre 2019. **Mantenido:** gana en los tres meses y la media ≥ +1,9 M. **Empate:** |media|
< 1,9 M. **Descartado:** lo demás. Informativo: corte de cada mes, ratio, % de la máxima, peor mes, precisión,
recall y BAJA+2 del mes.
Para tener S_train se reentrena el 73 + R1 igual que en la tanda de seis (mismas semillas y ventanas; ~15 min).
**Control:** las probabilidades de jul / ago / sep tienen que coincidir con las guardadas (≤ 1e-6); si no, se frena.

## 2020 (solo mirar, no decide)
Con las probabilidades guardadas del ensayo 2020 (principal), meses 202004–09. Como no hay modelos guardados,
la referencia es la que tendría un pipeline real con lo ya predicho: S_ref = promedio de S de los 3 meses
anteriores. Sin costo de entrenamiento.

## Limitaciones y autocrítica
- **Sesgo de la referencia en 2019:** las probabilidades en los meses de train son "dentro de muestra" (el modelo
  ya vio esos clientes) y suelen ser más altas: el ratio puede salir sistemáticamente < 1 y bajar el corte en
  todos los meses. Entonces la prueba mezclaría "proporcional" con "cortar más bajo". Se informa el ratio para
  verlo; si sale lejos de 1 en los tres meses, la conclusión es sobre el nivel del corte, no sobre la idea.
- La referencia de 2020 es otra (fuera de muestra, 3 meses anteriores): no son comparables 1 a 1.
- Con 3 meses y cortes que se mueven poco, la diferencia esperada es del orden del ruido: lo más probable es un
  empate, y la idea quedaría como alarma del reporte, no como regla de corte.
- Las probabilidades no están calibradas (undersampling r = 0,1 y peso 2): sirve el cociente, no el valor.

## Alternativas
1. Corte fijo 3.900 (la referencia). 2. N óptimo del último mes medido (perdió en 2020). 3. Proporcional con
referencia fuera de muestra (los meses anteriores): es la de 2020; en 2019 no hay meses anteriores predichos.

## Cómo se corre
`.venv/Scripts/python.exe -u auto_research/corte_proporcional/correr.py` (desde `py`), ~15–17 min.
