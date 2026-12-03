# BAJA+1 con menos importancia: tres variantes contra el 73 (plan fijado el 03/12/2026, ANTES de correr)

## Versión 2 (03/12/2026, después del control y ANTES de correr ninguna variante)
El control de la versión 1 falló (`log_control_cross_entropy.txt`): cross_entropy con etiquetas duras contra el 73
dio Spearman 0,94 y diferencias de hasta 0,70 en la probabilidad. Causa (código de LightGBM, `bagging.hpp`): el
undersampling por clase (pos/neg_bagging_fraction) solo se activa si el objective informa cuántas positivas hay,
y eso solo lo hace binary. Con cross_entropy se apaga **sin aviso** y como bagging_fraction es 1, cada árbol ve
todos los datos: era otro modelo.
**Cambio de implementación (no de la idea):** la etiqueta blanda e se arma con binary duplicando cada BAJA+1:
una copia con etiqueta 1 y peso e, otra con etiqueta 0 y peso 1 − e. La pérdida y sus derivadas son exactamente
las de cross_entropy con etiqueta e (gradiente p − e, hessiano p(1 − p)), y el undersampling sigue andando: la copia
1 se sortea con las bajas y la copia 0 con las CONTINUA, como cualquier negativa (así la etiqueta 0,3 está en la
misma escala que el resto del modelo con undersampling).
Diferencias menores: min_data_in_leaf cuenta las dos copias; los cortes posibles (bins) se calculan con las filas
duplicadas. peso03 no cambia (nunca usó cross_entropy). Control nuevo: el dataset sin duplicar con los pesos del 73
reproduce el 73 guardado (semilla 100, diferencia ≤ 1e-6). Regla, variantes y juez: sin cambios.
Script: `validar.py` versión 2. Lo de abajo es la versión 1.

Pedido de KSZ. Antecedentes: iteración 29 (BAJA+1 peso 0,5 sobre el vigente 21, sin peso de BAJA+2): empate,
+0,1 M. Otro grupo (PDF "resumen experimentos"): Ema, BAJA+1 peso 0,3, +8,06 M en agosto (el salto más grande de
su experimento); Caro, etiqueta blanda para BAJA+1, +0,42 M (no llegó a su margen).

## Variantes (en las tres: CONTINUA = 0 con peso 1, BAJA+2 = 1 con peso 2, todo lo demás igual al 73)
- **soft05:** BAJA+1 con etiqueta 0,5 (peso 1), objective cross_entropy.
- **soft03:** BAJA+1 con etiqueta 0,3 (peso 1), objective cross_entropy.
- **peso03:** BAJA+1 con etiqueta 1 y peso 0,3, objective binary (como el 73).

## Mecanismo
- **Peso (peso03):** BAJA+1 sigue diciendo "es una baja", pero su error cuenta 0,3. El modelo le presta menos
  atención; la dirección no cambia.
- **Etiqueta blanda (soft):** BAJA+1 dice "es 30 % (o 50 %) baja". El objetivo para esos clientes pasa a ser una
  probabilidad intermedia: el modelo aprende a ponerlos **entre** CONTINUA y BAJA+2. Eso es lo que pide la
  ganancia, que solo paga BAJA+2. cross_entropy es la misma pérdida logística del binary, pero acepta etiquetas
  entre 0 y 1; con etiquetas 0/1 es idéntica al binary.
- **Hipótesis a favor:** el diagnóstico del tope mostró más BAJA+1 que BAJA+2 arriba de todo; bajarles la
  importancia debería subir BAJA+2. **En contra:** BAJA+1 y BAJA+2 se parecen mucho (it 29, 30, 47); el peso 2 de
  BAJA+2 (it 69) ya hizo parte de este trabajo.
- Undersampling: LightGBM cuenta como positiva toda fila con etiqueta > 0, así que BAJA+1 sigue sorteándose con
  las bajas (0,732), como en el 73.

## Control previo (1 semilla, ~2 min)
cross_entropy con etiquetas duras (BAJA+1 = 1) tiene que dar lo mismo que el 73 (binary) con la semilla 100 en
agosto y septiembre: diferencia máxima < 1e-3 y Spearman ≥ 0,999. Verifica que cross_entropy y el undersampling se
comportan igual que en el 73. Si no, se frena.

## Juez (la regla de 3 meses)
10 semillas (100–109) contra el 73 con las mismas 10 semillas (guardado). Julio (train 201902–05), agosto y
septiembre (train 201903–06). **Octubre (201910) no se predice.** Cada variante contra el 73:
- **mantenido:** gana en los tres meses (ganancia meseta), media ≥ +1,9 M y el top5k medio no cae más de 5.
- **empate:** |media| < 1,9 M y el top5k no cae más de 5. **descartado:** lo demás.
- Si hay más de una mantenida, se elige la de mayor media (con sesgo de selección entre 3: lo confirmaría octubre,
  que decide KSZ). La comparación soft03 contra peso03 (etiqueta contra peso, mismo 0,3) se informa, no decide.
- Se anotan corte fijo 3.900 y AUC (no deciden). Con etiquetas blandas las probabilidades cambian de escala; la
  ganancia solo depende del orden.

## Limitaciones
- Tres variantes: tres oportunidades de ganar por azar. Margen 1,9 M calibrado con 5 semillas (conservador con 10).
- 400 árboles y el resto se eligieron con BAJA+1 = 1; no se re-afinan.
- 0,3 y 0,5 son valores tomados de antecedentes, no buscados: si empatan no descartan otro valor.

## Costo
Control ~2 min + 3 variantes x 10 semillas x 2 ventanas (~12 min cada variante) ≈ **40 min**, de a uno.
