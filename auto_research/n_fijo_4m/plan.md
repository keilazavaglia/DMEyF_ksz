# N fijo con el modelo 4m (plan fijado antes de correr, 05/12/2026)

**Pedido de KSZ:** el modelo principal es el 4m (4 meses de train), así que el N fijo tiene que salir de ese
modelo, no del 3.900 (máximo de la curva de septiembre 2019 con el modelo del auto-research, un solo mes).

**Hipótesis:** el N que maximiza la ganancia sumada de julio, agosto y septiembre 2019 con el 4m está entre
3.500 y 4.500, y la curva es plana cerca del máximo (cambiar unos cientos de envíos mueve poco la ganancia).

**Mecanismo:** el N óptimo depende de cuántas BAJA+2 hay arriba de la lista. Cada estímulo vale la pena mientras
la probabilidad de BAJA+2 del cliente sea mayor que 27.500 / 1.100.000 ≈ 2,5 %. Un modelo distinto ordena
distinto y puede mover ese punto; sumar tres meses reduce el peso de un mes raro.

**Método (no entrena nada):**
- Predicciones guardadas del 4m (10 semillas, promedio) en `C:/Users/keila/datos/optuna_4meses/modelo_4m`.
- Curva de ganancia por mes, suavizada como la meseta del juez (promedio móvil de 2.001 clientes).
- **N elegido = máximo de la suma de las tres curvas suavizadas.** Se informa también el máximo crudo.
- Por mes: N óptimo, ganancia con el N elegido, con 3.900 y con el óptimo del mes (% de la máxima).
- Planitud: rango de N con la suma a menos de 1 M de la máxima.
- Ruido: el mismo cálculo con cada semilla sola (10 valores de N).
- Control: la curva en 3.900 tiene que coincidir con `gan_corte` del juez.
- **Octubre 2019 no se mira.** 2020 (enero a abril, lo único del 4m que existe, `ensayo_2020/prueba_4m`):
  solo chequeo exploratorio, no elige.

**Lectura fijada antes:**
- Si 3.900 queda dentro del rango plano (a < 1 M de la suma máxima): 3.900 sigue siendo válido; cambiarlo
  es indistinguible del ruido. Se puede redondear al N elegido por coherencia, pero no hay ganancia medible.
- Si queda afuera: se propone el N elegido redondeado a 100.
- En cualquier caso **la decisión de pasar a fijo y qué número usar es de KSZ**; el pipeline no se toca.

**Alternativas consideradas:**
1. Máximo de la suma de 3 meses (elegida): un número que anda bien en los tres.
2. Mediana de los 3 N óptimos por mes: más simple, pero ignora cuánto se pierde fuera del óptimo de cada mes.
3. Maximin (el N que maximiza el peor % de la máxima entre meses): más conservador; se puede leer de las mismas
   curvas si la suma da un N que castiga mucho a un mes.

**Limitaciones / autocrítica:**
- Son los mismos 3 meses que el juez usa para elegir modelos: el N queda algo ajustado a ellos (optimista).
- Tres meses es poco; el ruido entre semillas puede mover el N varios cientos.
- La suavización de 2.001 clientes achata la curva: el "plano" es en parte efecto de suavizar.
- Los meses con más clientes que otros se cortan al largo del más corto (no afecta: el máximo está en ~4.000).
