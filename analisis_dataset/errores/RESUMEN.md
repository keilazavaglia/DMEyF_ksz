# Análisis de errores del modelo 69: ¿qué BAJA+2 no agarra y por qué?

**Fecha:** 01/12/2026 · **Script:** `errores.py` (no reentrena; usa predicciones guardadas) · **Salidas:** CSV y PNG en esta carpeta

## 0. En pocas líneas

- Con el corte de producción (**3.921 envíos**) el 69 agarra el **55,5 %** de las BAJA+2, y es muy estable entre meses (53,8 % a 56,6 %).
- De las que pierde, **1 de cada 4 queda cerca del corte** (puestos 3.922 a 7.842) y **3 de cada 4 quedan lejos** (puesto mayor a 7.842, muchas por debajo del 20.000).
- Las que agarra son clientes **ya apagados**: pocos movimientos, saldo negativo, sin consumo con Visa, y 1 de cada 4 en mora o con la tarjeta en cierre.
- Las que pierde lejos **no son clientes nuevos sin historia** (al revés: tienen más antigüedad que las agarradas). Son clientes **todavía activos** que se parecen a un CONTINUA "flojo": más movimientos, saldo positivo, usan la Visa, 1 de cada 4 cobra el sueldo en el banco, 1 de cada 7 tiene más de $100.000.
- **La caída fuerte de esas perdidas ocurre en m+1**, el mes que el modelo no ve: el consumo con Visa cae de $4.400 a $1.200 y el saldo de $3.150 a $1.050. En el mes de la foto solo hay una caída suave. Buena parte de este error **no se puede arreglar con variables del mes**: la información todavía no existe.

## 1. Qué se hizo

**Predicciones** (todas del mismo modelo 69, promedio de 5 semillas):

| Mes | Origen | Train |
|---|---|---|
| 201907 | `auto_research/rejuicio/julio/069` | 201902–05 |
| 201908 | `auto_research/iteraciones/069` | 201903–06 |
| 201909, 201910 | `auto_research/iteraciones/069/test` | 201903–06 |

**Corte:** 3.921, los envíos que el 69 eligió en 201908 ("corte ciego", lo que pasaría en producción). Grupos de BAJA+2 por su puesto en el ranking del mes:

- **agarrada:** puesto ≤ 3.921
- **perdida cerca:** 3.921 < puesto ≤ 7.842 (2 × corte)
- **perdida lejos:** puesto > 7.842

Se comparan contra 5.000 CONTINUA por mes y contra las BAJA+1 (referencia).

**El truco para "¿se van de golpe?":** una BAJA+2 del mes *m* todavía es cliente en *m+1* (se va en *m+2*). Así que se pueden ver sus valores en m-2, m-1, m **y m+1**. Lo que cambia entre m-2 y m, el modelo lo puede ver; lo que cambia recién en m+1, no.

## 2. ¿Cuántas agarra y dónde quedan las otras?

| Mes | Agarradas | Perdidas cerca | Perdidas lejos | BAJA+2 | % agarradas |
|---|---|---|---|---|---|
| 201907 | 371 | 81 | 204 | 656 | 56,6 % |
| 201908 | 301 | 54 | 188 | 543 | 55,4 % |
| 201909 | 331 | 80 | 204 | 615 | 53,8 % |
| 201910 | 354 | 84 | 194 | 632 | 56,0 % |
| **Total** | **1.357** | **299** | **790** | **2.446** | **55,5 %** |

¿Qué tan "cerca" quedan? Los 4 meses juntos, por tramo de puesto:

| Puesto en el ranking | BAJA+2 | % de las BAJA+2 | Prob. mediana | Clientes en el tramo (4 meses) | **% de BAJA+2 en el tramo** |
|---|---|---|---|---|---|
| 1 – 1.000 | 793 | 32,4 % | 0,91 | 4.000 | **19,8 %** |
| 1.001 – 2.000 | 292 | 11,9 % | 0,62 | 4.000 | 7,3 % |
| 2.001 – 3.921 | 272 | 11,1 % | 0,45 | 7.684 | 3,5 % |
| 3.922 – 7.842 | 299 | 12,2 % | 0,29 | 15.684 | 1,9 % |
| 7.843 – 10.000 | 108 | 4,4 % | 0,18 | 8.632 | 1,3 % |
| 10.001 – 20.000 | 279 | 11,4 % | 0,10 | 40.000 | 0,7 % |
| 20.001 – 50.000 | 247 | 10,1 % | 0,03 | 120.000 | 0,2 % |
| más de 50.000 | 156 | 6,4 % | 0,005 | ~330.000 | < 0,05 % |

![Puestos](g1_puestos.png)

**Cómo leer la última columna (la clave del análisis).** Mandar un estímulo cuesta $27.500 y acertar una BAJA+2 paga $1.072.500. Entonces un estímulo **conviene solo si la chance de que sea BAJA+2 supera ~2,5 %** (27.500 / 1.100.000). Eso pasa hasta el puesto ~3.900 y deja de pasar justo después: en el tramo 3.922–7.842 la tasa es 1,9 %, **por debajo del punto de equilibrio**. O sea:

- **Las "perdidas cerca" no son un error del corte**: mandarles estímulo a todas costaría más de lo que se gana (se ganarían ~75 BAJA+2 por mes, $80 M, pero con ~3.850 estímulos errados, $106 M). El corte de 3.921 está bien puesto en promedio.
- Para recuperarlas, el modelo tiene que **ordenar mejor**, no cortar distinto: subirlas por encima de clientes que hoy están arriba.
- Las probabilidades del modelo **no son probabilidades reales** (0,29 en el tramo donde la tasa real es 1,9 %), porque el modelo entrena con undersampling de CONTINUA (r = 0,1) y peso 2 en las BAJA+2. Sirven para ordenar, no para leerlas como "% de que se vaya". Por eso el razonamiento de arriba usa la tasa real del tramo y no la probabilidad.

## 3. ¿Quiénes son? Perfil por grupo

Medianas (4 meses juntos):

| Grupo | Clientes | Antigüedad (meses) | Edad | Productos | Movimientos 90 d | Saldo total | Caja de ahorro | Consumo Visa | Prob. |
|---|---|---|---|---|---|---|---|---|---|
| agarrada | 1.357 | 65 | 44 | 6 | 14 | −4.120 | 0 | 0 | 0,77 |
| perdida cerca | 299 | 72 | 46 | 7 | 19 | 12 | 203 | 0 | 0,29 |
| perdida lejos | 790 | **107** | 47 | 7 | **57** | **3.150** | **4.125** | **4.424** | 0,055 |
| BAJA+1 | 2.423 | 76 | 45 | 6 | 17 | −354 | 1 | 0 | 0,61 |
| CONTINUA (muestra) | 20.000 | 123 | 45 | 8 | 102 | 21.079 | 13.100 | 11.612 | 0,007 |

% de cada grupo con cada rasgo (`indicadores_por_grupo.csv`):

| Rasgo | Agarrada | Perdida cerca | Perdida lejos | BAJA+1 | CONTINUA |
|---|---|---|---|---|---|
| Antigüedad < 12 meses | 3,2 | 5,0 | 3,2 | 3,1 | 2,1 |
| No estaba en m-2 (sin historia) | 0,1 | 2,0 | 3,7 | 1,4 | 3,6 |
| Cobra sueldo en el banco | 3,5 | 6,4 | **22,8** | 6,9 | 49,6 |
| Mora en la Visa | **26,0** | 6,4 | 2,3 | 9,0 | 1,4 |
| Tarjeta en proceso de cierre | **20,9** | 1,3 | 0,5 | 24,3 | 0,3 |
| Saldo total negativo | **78,1** | 46,2 | 29,1 | 55,6 | 20,5 |
| Sin consumo con Visa | 76,0 | 55,5 | 25,4 | 72,3 | 14,4 |
| Menos de 30 movimientos en 90 d | 75,6 | 66,6 | 27,3 | 66,1 | 11,5 |
| Movimientos caen ≥ 50 % de m-2 a m | **46,1** | 16,4 | **3,7** | 35,3 | 1,8 |
| Saldo cae ≥ 50 % de m-2 a m | 81,8 | 56,2 | 45,1 | 64,2 | 34,4 |
| Movimientos caen ≥ 50 % de m a m+1 (*no visible*) | 37,8 | 14,0 | 5,2 | — | 1,2 |
| Deja de cobrar sueldo de m a m+1 (*no visible*) | 0,7 | 2,3 | **7,5** | — | 1,0 |
| Edad < 35 | 20,0 | 16,7 | 19,0 | 18,4 | 18,1 |
| Edad ≥ 60 | 17,1 | 22,1 | **25,8** | 21,0 | 18,3 |
| Saldo > $100.000 | 1,0 | 3,3 | **15,1** | 4,3 | 25,3 |

El patrón **se repite en los 4 meses** (`indicadores_por_mes.csv`): por ejemplo, "cobra sueldo" en las perdidas lejos da 25,5 / 23,4 / 22,1 / 20,1 % y en las agarradas 3,2 / 2,7 / 4,2 / 3,7 %. No es ruido de un mes.

![Rasgos](g3_rasgos.png)

## 4. Respuesta a cada pregunta

### 4.1 ¿Son clientes nuevos sin historia? **No.**
Las perdidas lejos tienen **más antigüedad** (107 meses) que las agarradas (65). Solo el 3,7 % no estaba en m-2, lo mismo que los CONTINUA (3,6 %). La falta de lags no explica el error.

### 4.2 ¿Se van de golpe, sin apagarse antes? **Sí, en buena parte.**

![Trayectorias](g2_trayectorias.png)

- **Agarradas:** se van apagando a la vista: movimientos 24 → 20 → 14 (−43 % entre m-2 y m), saldo cada vez más negativo. El modelo las ve venir.
- **Perdidas lejos:** entre m-2 y m los movimientos bajan apenas 64 → 57 (−11 %) y el consumo con Visa está **plano** (4.710 → 4.424). Lo único que se mueve algo es el saldo (5.790 → 3.150 entre m-1 y m). La caída grande llega **en m+1**: consumo Visa 4.424 → 1.175 (−73 %), saldo → 1.050, y el 7,5 % deja de cobrar el sueldo. Para el modelo, en la foto, siguen siendo clientes activos.
- **Perdidas cerca:** ya estaban apagadas desde antes (movimientos ~20, saldo ~0, sin Visa) pero **estables**: no caen. Se parecen a muchos CONTINUA "dormidos" que no se van, y por eso quedan mezcladas con ellos.

### 4.3 ¿Hay un segmento? **Sí: clientes activos y con plata.**
Las perdidas lejos están sobrerrepresentadas entre los que **cobran sueldo en el banco** (23 % contra 3,5 % de las agarradas), los de **saldo alto** (15 % con más de $100.000 contra 1 %) y los **mayores de 60** (26 % contra 17 %). Y casi nunca tienen mora o la tarjeta en cierre, que son las señales más fuertes que usa el modelo.

### 4.4 ¿Quedaron cerca del corte? **La mayoría no.**
El 28 % de **todas** las BAJA+2 queda más abajo del puesto 10.000, donde la tasa de BAJA+2 es menor al 1 %. Para el modelo son indistinguibles de un CONTINUA.

## 5. Dos tipos de error, dos tratamientos

| Tipo | Cuántas | Qué les pasa | ¿Se puede arreglar? |
|---|---|---|---|
| **Apagadas estables** (perdidas cerca) | ~12 % de las BAJA+2 | Ya están dormidas pero no caen; se mezclan con CONTINUA dormidos | Quizás, si alguna variable separa al dormido que se va del que se queda. El corte no es el problema |
| **Activas que se van de golpe** (perdidas lejos) | ~32 % | Se apagan en m+1, cuando el modelo ya predijo | Parcialmente. La señal fuerte todavía no existe en la foto; solo hay pistas suaves (el saldo baja) |

## 6. Hipótesis para probar en el auto-research

Todas con la regla de siempre: **una modificación por prueba contra el 69**, 5 semillas, decidir en 201908 y **confirmar en dos meses no usados** con el **corte ciego**. Gana si es positiva en los dos meses y la media supera el margen (2,44 M, idealmente el margen ampliado de 3,3 M por el ruido de especificación). Además, **volver a correr `errores.py` sobre las predicciones nuevas**: la hipótesis se confirma si baja el número de perdidas del grupo al que apunta, y no solo la ganancia total.

### H1. "Fuga de plata": la plata se va antes que el cliente
- **Observación:** en las perdidas lejos el saldo cae 46 % entre m-1 y m mientras los movimientos casi no cambian. Puede ser que estén **sacando la plata** (transferencias a otro banco, compra de dólares) antes de cerrar.
- **Cambio:** agregar 3 o 4 variables de salida de dinero relativas al saldo: `mtransferencias_emitidas / (saldo de m-1)`, `mextraccion_autoservicio / (saldo de m-1)`, cambio relativo en `mcaja_ahorro_dolares` y `mplazo_fijo`.
- **Mecanismo:** un cliente que vacía las cuentas sin bajar los movimientos tiene una relación salida/saldo alta que hoy no está como variable (el delta de saldo no distingue "gasté" de "transferí afuera").
- **Antes de entrenar (barato):** agregar estas variables a `errores.py` y verificar que separan a las perdidas lejos de los CONTINUA. Si no las separan, la hipótesis se descarta sin gastar una corrida.
- **Confirma:** gana con la regla y bajan las perdidas lejos. **Refuta:** empate o pierde, o la ganancia sube pero por otro grupo (sería suerte).

### H2. Desvío respecto de su propia historia (ventana de 6 meses)
- **Observación:** las perdidas lejos parten de un nivel alto (64 movimientos), así que una caída a 57 parece normal comparada con el resto, pero puede ser rara **para ese cliente**.
- **Cambio:** para `ctrx_quarter`, `mcuentas_saldo`, `mtarjeta_visa_consumo` y `mpayroll`: valor de m dividido por la mediana de m-6 a m-1.
- **Mecanismo:** cambia la referencia de "comparado con todos" a "comparado consigo mismo".
- **Aviso honesto:** en el bloque 2 ya se probaron ventanas y pendientes y no se mantuvieron. Este análisis explica por qué: la caída fuerte está en m+1. Espero un efecto chico, probablemente dentro del ruido. La pondría **después** de H1.

### H3. Corte adaptativo por mes
- **Observación:** el corte fijo está bien en promedio (sección 2), pero la cantidad de BAJA+2 varía de 543 a 656 por mes, y en 201910 convenía mandar más.
- **Cambio:** que N dependa de la cantidad esperada de BAJA+2 del mes (suma de probabilidades **calibradas**, por ejemplo con una regresión isotónica sobre el mes de validación), en vez de un N fijo.
- **Mecanismo:** el tramo del corte está muy cerca del equilibrio (1,9 % a 3,5 %), así que ajustar N al mes puede sumar o restar unos pocos millones.
- **Limitación:** no cambia el orden, así que **no recupera perdidas lejos**. Hay muy pocos meses para evaluar una regla de corte (4) y la calibración agrega un paso que puede fallar. Es una mejora de política, no de modelo.

### H4. ¿Los segmentos ayudan a las "activas"? (para la prueba de segmentación que está corriendo)
- **Observación:** las perdidas lejos se concentran entre los que cobran sueldo y los de saldo alto, un segmento donde las bajas son raras y se parecen a los CONTINUA.
- **Propuesta:** cuando termine la prueba de segmentación, pasar sus predicciones por `errores.py` y mirar si bajan las perdidas lejos **dentro de ese segmento**. Es la forma de saber si la segmentación ataca este error o solo reordena el tope.
- **Criterio:** si las perdidas lejos con sueldo bajan al menos un 20 % en los dos meses de confirmación sin que suban las del resto, la segmentación sirve para esto.

### Lo que este análisis dice que **no** vale la pena
- **Variables para clientes nuevos o sin historia:** son el 3 % de las perdidas, igual que en la población.
- **Bajar el corte para agarrar las "cerca":** el tramo tiene 1,9 % de BAJA+2, por debajo del 2,5 % de equilibrio. Pierde plata.

## 7. Limitaciones y autocrítica

1. **Es un análisis descriptivo, no causal.** Muestra en qué se diferencian las perdidas, no qué variable nueva las va a recuperar. Las hipótesis hay que probarlas.
2. **Sesgo de mirar los errores:** al buscar rasgos de las perdidas en los mismos meses donde se las identificó, es fácil encontrar diferencias que después no generalizan. Lo mitiga que el patrón se repite en los 4 meses, pero las hipótesis se tienen que confirmar en meses no usados.
3. **El umbral de "cerca/lejos" (2 × corte) es arbitrario.** La tabla de tramos muestra el detalle completo.
4. **Las medianas esconden dispersión.** Por ejemplo, `mpayroll` tiene mediana 0 en todos los grupos (la mitad no cobra sueldo) y por eso se usa el % que cobra.
5. **Julio viene de un 69 entrenado con otros meses** (201902–05). Es el mismo modelo con la ventana corrida, pero no exactamente el mismo.
6. **Algunas perdidas lejos pueden ser bajas imposibles de prever** (fallecimiento, mudanza al exterior, una oferta de otro banco). El exceso de mayores de 60 es compatible con eso, pero no se puede verificar con estos datos. Si es así, hay un techo para el % que cualquier modelo puede agarrar.

## 8. Chequeos baratos posteriores (01/12, `errores_extra.py`, sin reentrenar)

### 8.1 H1 "fuga de plata": **descartada antes de entrenar**
Población: los 514.996 clientes que el 69 **no** manda (puesto > 3.921, 4 meses), con 1.089 BAJA+2 (0,21 %). Dirección fijada antes de mirar: más salida = más riesgo.

| Variable | AUC en no enviados | AUC dentro de deciles de prob. del 69 (info nueva) | % BAJA+2 en los 1.000 primeros por mes |
|---|---|---|---|
| Transferencias emitidas / saldo m-1 | 0,42 | 0,50 | 0,15 % |
| Extracciones / saldo m-1 | 0,38 | 0,50 | 0,08 % |
| Compra de dólares / saldo m-1 | 0,49 | 0,51 | 0,08 % |
| Salida total / saldo m-1 | 0,37 | 0,50 | 0,08 % |
| Caída caja de ahorro en dólares | 0,53 | 0,50 | 0,10 % |
| Caída plazo fijo + inversiones | 0,50 | 0,50 | 0,10 % |
| (ref., ya en el modelo) caída del saldo total | 0,54 | 0,51 | 0,18 % |
| (ref.) probabilidad del 69 | 0,84 | — | 2,50 % |

- Ninguna variable de salida de plata llega ni cerca del 2,5 % de equilibrio (todas ≤ 0,15 %).
- El AUC **menor a 0,5** dice que la idea iba al revés: los que sacan plata son clientes **activos** que se quedan; las perdidas lejos sacan **menos** (mediana de salida/saldo = 0, contra 0,18 de los no BAJA+2).
- Dentro de cada decil de probabilidad del 69 el AUC es 0,50: **no hay información nueva**. Lo poco que dicen, el modelo ya lo sabe.
- La caída del saldo de las perdidas lejos (sección 4.2) **no es una fuga hacia otro banco** que se vea en estas variables.

**Conclusión:** no vale la pena gastar una corrida en H1.

### 8.2 H4 clusters: **no atacan este error**
Con el mismo corte, las 6 variantes de clusters (c01–c06) dejan prácticamente igual las perdidas lejos (julio 199–206 contra 204 del 69; septiembre 205–210 contra 204) y las perdidas lejos que cobran sueldo (51–52 contra 52; 45–47 contra 45). Octubre no se miró, porque no se había usado en esa prueba. Cuando termine la prueba de segmentación que está corriendo ahora, conviene pasarla por el mismo chequeo.

### 8.3 Mayores de 60: ¿fallecimientos?
Edad de las perdidas lejos: mediana 47 (las agarradas, 44); 60–69 años: 16,5 % (11,8 % en las agarradas); 70 o más: 9,4 % (5,3 %). Hay un exceso de mayores, pero chico: unos 60 clientes en 4 meses.

¿Vuelven después? Se miró en el crudo hasta **202108**:

| Grupo | <35 | 35–59 | 60–69 | 70+ |
|---|---|---|---|---|
| Agarrada: % que vuelve | 1,1 | 1,4 | 1,2 | 0,0 |
| Perdida lejos: % que vuelve | 1,3 | 3,9 | **6,9** | 4,1 |
| Perdida lejos: % sin caída previa de movimientos | 71 | 74 | 79 | 80 |
| Perdida lejos: % con consumo Visa que pasa a 0 en m+1 | 17 | 18 | 12 | 15 |

- **Casi nadie vuelve, en ningún grupo**, así que "no vuelve" no sirve para distinguir fallecimientos.
- Los de 60–69 perdidos lejos son los que **más** vuelven (6,9 %): al menos esos no son fallecimientos.
- Los mayores **no se cortan más de golpe** que los jóvenes en m+1 (el consumo Visa a cero es incluso menos frecuente). Una firma de fallecimiento, con todo a cero de un mes al otro, no aparece concentrada en los mayores.
- Lo que sí tienen todas las perdidas lejos, de cualquier edad, es que **no se apagan antes** (71–80 % sin caída previa).

**Conclusión:** los datos **no muestran** que el exceso de mayores sean fallecimientos, aunque tampoco lo pueden descartar para unos pocos casos: no hay ninguna variable de fallecimiento, y una cuenta de alguien que murió puede seguir abierta meses (sucesión) y cerrarse sin movimientos. Lo más probable es que sea un efecto menor dentro del patrón general: **clientes activos que se van sin aviso, a cualquier edad**.

### 8.4 ¿Hay algo que distinga a las perdidas lejos de un CONTINUA igual a ellas? (`gemelos.py`)

**Idea.** Comparar las perdidas lejos contra todos los CONTINUA mezcla dos cosas: lo que las distingue y lo que distingue a su *perfil* (son más activas, tienen más saldo). Para aislar lo primero, a cada perdida lejos se le buscan **5 "gemelos" CONTINUA**: mismo mes, también fuera del envío (puesto > 7.842), misma condición de cobrar sueldo, y los más parecidos en movimientos, saldo, sueldo, edad y antigüedad. Si con gemelos sigue habiendo una variable distinta, es una pista nueva.

**Emparejamiento logrado** (medianas): movimientos 57 contra 56, saldo $3.150 contra $3.281, edad 47 y 47, antigüedad 107 y 107, productos 7 y 7. Los grupos quedaron iguales en el perfil.

**Qué se comparó:** las 152 variables en m y su cambio contra m-1 y m-2 (450 comparaciones válidas). Por cada una: AUC univariado (0,5 = no distingue) y diferencia estandarizada *d*.

**Umbral fijado antes de mirar:** |AUC − 0,5| ≥ 0,05 **y** |d| ≥ 0,2 **y** el mismo signo en al menos 3 de los 4 meses.

**Resultado: 0 variables superan el umbral.** Lo más fuerte (estable en los 4 meses, pero chico):

| Variable | AUC | d | Mediana perdidas | Mediana gemelos |
|---|---|---|---|---|
| Consumo Visa del mes (`mtarjeta_visa_consumo`) | 0,41 | −0,13 | $4.424 | $8.515 |
| Compras con Visa (`ctarjeta_visa_transacciones`) | 0,41 | −0,17 | 4 | 6 |
| Cambio de movimientos vs m-1 / m-2 | 0,44 | −0,16 / −0,14 | −1 / −2 | 0 / 0 |
| Saldo de la Visa | 0,44 | 0,09 | $5.756 | $9.624 |
| Pago mínimo Visa | 0,45 | 0,17 | $428 | $798 |
| Deuda de préstamo personal | 0,46 | −0,08 | 24 % tiene | 32 % tiene |

Lectura: frente a su gemelo, la perdida lejos **usa un poco menos la Visa** (la mitad de consumo) y tiene **un leve descenso de movimientos**. Productos, débitos automáticos, seguros, plazo fijo, inversiones, canales, cambios de tarjeta: **nada se mueve**.

**¿Sirve para mandar estímulo?** Tomando el 5 % más extremo de cada una de esas variables entre los no enviados, la tasa de BAJA+2 queda entre **0,12 % y 0,55 %**, contra el **2,5 %** que haría falta. Ni la mejor sirve.

**Conclusión para el informe:** *con los datos del banco del mes de la foto y de los dos anteriores, las BAJA+2 "perdidas lejos" (~32 % de las BAJA+2) no se distinguen de forma útil de clientes CONTINUA con el mismo perfil.* Hay una señal débil y consistente (menos uso de la Visa), que el modelo ya aprovecha en parte (prob. mediana 0,055 contra 0,020 de sus gemelos), pero no alcanza para que estimularlas sea rentable. Su baja se decide o se ve recién en m+1: son **no predecibles con estos datos** a dos meses.

**Limitaciones:** (1) se miró variable por variable; una combinación podría distinguir algo más, pero esa combinación es justamente lo que hace el modelo, y entre los no enviados ya no supera el equilibrio. (2) El umbral de *d* es sensible a valores extremos en montos muy asimétricos; por eso el criterio principal es el AUC, y ninguna llega a 0,40/0,60. (3) Los gemelos se eligen con reposición, así que algunos CONTINUA cuentan más de una vez.

### 8.5 Prueba aparte: modelo especialista para los "activos estables" (`especialista.py`)

**Diseño (fijado antes de correr).**
- **Grupo S:** clientes con 30 movimientos o más en 90 días y sin caída contra m-2. Es una regla observable, que no usa la clase ni el ranking del 69.
- **Especialista:** la misma receta del 69 (variables, hiperparámetros, 568 árboles, r = 0,1, peso 2, semillas 100–104, train 201903–06), con una sola diferencia: entrena **solo con S**.
- **Regla:** sirve si en 201908 y 201909 el AUC en S supera al del 69 por 0,01 o más **y** la ganancia de agregar al envío del 69 los mejores de S no enviados (ordenados por el especialista) supera a la de ordenarlos por el 69, con un promedio de 2,3 M o más. 201910 confirma.

**Resultado: no sirve.**

| | 201908 | 201909 | 201910 |
|---|---|---|---|
| Clientes en S (% de la cartera) | 103.675 (79 %) | 106.376 (80 %) | 108.407 (80 %) |
| BAJA+2 en S (ya enviadas por el 69) | 139 (26) | 164 (29) | 159 (21) |
| AUC del 69 en S | **0,844** | **0,847** | **0,847** |
| AUC del especialista en S | 0,838 | 0,836 | 0,834 |
| BAJA+2 en los 1.000 primeros no enviados: 69 | **17** | **19** | **22** |
| ídem especialista | 12 | 17 | 13 |
| Mejor ganancia agregando de S: ordenando por el 69 | +2,3 M (k = 197) | +2,6 M (k = 384) | +0,4 M (k = 24) |
| ídem ordenando por el especialista | +0,8 M (k = 10) | 0 (k = 0) | +1,3 M (k = 114) |

- El especialista **separa peor** que el modelo general dentro de su propio grupo (−0,006 a −0,013 de AUC en los tres meses) y concentra **menos** BAJA+2 entre los no enviados.
- Por qué: el grupo es el 80 % de la cartera pero tiene solo ~25 % de las bajas (1 cada ~700 clientes). El especialista aprende con ~1.050 positivos, contra ~4.900 del 69, y pierde lo que el modelo general aprende de las bajas "que se apagan", que también sirve para ordenar a los activos.
- Las ganancias "agregadas" son chicas e inestables (k de 0 a 384): es ruido alrededor del corte, no un grupo recuperable.

**Qué haría falta para que valga la pena.** Entre los activos estables que el 69 no manda, los 1.000 mejores tienen hoy ~1,7–2,2 % de BAJA+2, apenas debajo del 2,5 % de equilibrio. Para que agregar clientes de este grupo pague con claridad, habría que llevar esa tasa a **4–5 % o más** (más del doble). Eso no sale de reordenar las mismas variables. Haría falta **información nueva** que anticipe la decisión, por ejemplo: reclamos o contactos con el banco, consultas por la baja, logins y uso de la app (vacía en el primer semestre de 2019), transferencias del sueldo a otro banco, ofertas de la competencia u otros datos externos. Ninguno de esos datos está en el dataset.

## 9. Archivos

| Archivo | Contenido |
|---|---|
| `errores.py` | Script (comentado) |
| `conteo_por_mes.csv` | Agarradas y perdidas por mes |
| `tramos_de_puesto.csv` | BAJA+2 por tramo del ranking |
| `medianas_por_grupo.csv` | Perfil por grupo |
| `indicadores_por_grupo.csv`, `indicadores_por_mes.csv` | % con cada rasgo, total y por mes |
| `trayectoria_*.csv` | Medianas en m-2, m-1, m, m+1 |
| `g1_puestos.png`, `g2_trayectorias.png`, `g3_rasgos.png` | Gráficos |
