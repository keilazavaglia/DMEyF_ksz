# Percentil del mes agregado al nominal, en 2020 — plan y regla (EXPLORATORIO, fijados antes de correr)

Fecha: 09/12/2026. Pedido de KSZ: ver la prueba 6 de hoy (`auto_research/cinco_pruebas`, commit 9ba8954:
modelo 4m + R1 + percentil del mes de cada monto, **sin sacar el nominal**) en 2020, mes a mes, contra S1.
En 2019 (juez jul/ago/sep) empató: −0,14 M de meseta (−1,7 / −0,7 / +2,0). **No decide nada**: 2020 es
"medio trampa"; informa, y KSZ decide. No toca el pipeline ni `MODELO_VIGENTE.md`.

## Hipótesis y mecanismo

- **Hipótesis:** en 2020 la inflación es más alta y más pareja que en 2019, así que un mismo monto nominal
  significa menos cada mes. El percentil del mes ordena a los clientes **dentro del mes**, sin importar el
  nivel de precios: un modelo entrenado con m−5..m−2 vería en m un "saldo en el percentil 10" igual que en
  train, mientras que el nominal se corre hacia arriba. Si eso importa, el percentil debería ayudar más en los
  meses lejos del train y con más inflación (abril–julio 2020).
- **Por qué podría no ayudar (lo esperable):** dentro de un mes el percentil ordena igual que el monto; los
  árboles cortan por orden, así que dentro del mes no hay información nueva. Solo puede ayudar entre meses
  (train ≠ predicción). En 2019 no ayudó, y el ajuste por inflación en 2020 (mediana, percentil, IPC en
  reemplazo del nominal, `inflacion/`) perdió las tres veces. Acá el nominal se queda, así que el riesgo de
  perder es menor, pero la ganancia esperada también.

## Diseño

- **Nuevo:** modelo 4m (hiperparámetros de `optuna_4meses`, 275 árboles) + R1 + 73 columnas `<monto>_pct`
  (percentil del mes, 0 a 1, calculado después de R1). Código idéntico a `cinco_pruebas.leer` variante
  `percentil`. Ventana móvil de 4 meses (m−5..m−2), reentrenado mes a mes como el pipeline. 202001–202007.
- **Referencia pareada:** el mismo modelo sin las 73 columnas, mismo código, mismas semillas 100–109.
  202001–04 ya guardada (`datos/optuna_largo/2020/modelo_4m_v4`); 202005–07 se calcula con este script.
  **Control:** se recalcula la referencia de 202004 y tiene que coincidir con la guardada (dif ≤ 1e-9); si no,
  se frena.
- **Dato aparte (no juez):** Δ contra el S1 del almacén del pipeline (los números que pasó el hilo de la tabla
  mensual: ene 263,5; feb 28,1; mar 162,3; abr 185,4; may 241,5; jun 274,5; jul 190,9). Ese S1 no es
  bit a bit esta receta (correlación 0,9988 con la referencia en 202001; implementación del pipeline), así que
  comparar contra él mezcla el efecto del percentil con diferencias de código.
- **Clase:** oráculo del ensayo (201911–202009, igual a la presencia en el crudo; se verifica contra la
  presencia antes de entrenar). Para los meses de train anteriores a 201911, presencia.
- **Medición:** corte fijo 4.100 (el N fijo del pipeline); máximo exacto de la curva y su N; % del máximo; AUC.

## Regla (fijada antes; misma vara que el 2 × 2 de 2020, llevada a 7 meses)

**Gana** si la media de Δ a 4.100 es **≥ +2,7 M por mes** y gana **≥ 5 de 7 meses**. Si no, **no gana**.

## Alternativas consideradas

1. **Comparar directo contra el S1 del pipeline** (lo más barato: no recalcula la referencia de may–jul).
   Descartada como juez: no es pareada (otro código), y una diferencia de 1–3 M por mes puede venir de ahí.
2. **Reemplazar el nominal por el percentil** (no agregarlo). Ya se probó en 2020 (`inflacion/`, variante
   percentil sobre el 73 + R1): perdió. No es lo que pidió KSZ.
3. **Una sola semilla para abaratar.** Descartada: con una semilla el ruido entre semillas (~2–3 M por mes)
   tapa cualquier efecto esperable.

## Limitaciones

- 2020 ya se miró muchas veces: es exploratorio, no confirma nada.
- Solo predicción promediada (no por semilla): no hay Δ AUC pareado ni desvío entre semillas.
- Un corte fijo es un solo punto de la curva: se informa también el máximo, para no leer ruido de un punto.
- 202002 tiene pocas BAJA+2 (213): mes muy ruidoso.

## Autocrítica

- La prueba de 2019 ya dio empate y el mecanismo (orden dentro del mes) predice empate; lo más probable es
  que esto confirme el empate. Vale como chequeo de que la inflación de 2020 no cambia la conclusión.
- La regla de 5 de 7 es una adaptación mía del 3 de 4 de antes; no tiene más respaldo que la proporción.
- Con 7 meses, el umbral de +2,7 M por mes es ruido-dependiente: un mes atípico (feb) puede mover la media.

## Tiempo

Referencia: ~4,6 min por mes con 10 semillas; con 73 columnas más, ~5,5 min. Control (202004) + 7 meses del
percentil + 3 de referencia = 11 entrenamientos → **~55–65 min**, en serie, sin nada más corriendo.
