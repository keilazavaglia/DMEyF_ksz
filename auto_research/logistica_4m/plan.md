# Regresión logística, sola y mezclada con el modelo 4m: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Pedido de KSZ ("¿la logística no ayuda?" → "sí"). Oficial (2019, juez de siempre).

## Qué es y por qué probarla

La **regresión logística** es el modelo de clasificación más simple: le pone un peso (coeficiente) a cada
variable, los suma y pasa el resultado por una curva en forma de S que lo convierte en probabilidad. Ejemplo: "cada
1.000 $ menos en la caja de ahorro suma tanto a la chance de irse". A diferencia de los árboles, solo ve efectos
**en línea recta** (más de esto, más chance), sin interacciones salvo que se las demos armadas.

Por eso sola casi seguro pierde contra el 4m. La razón para probarla es otra: **un ensamble suma cuando los modelos
se equivocan en clientes distintos**. Una logística ordena a los clientes de otra manera que un árbol; si en el
borde de la lista acierta en algunos que el 4m no ve, el promedio puede mejorar.

## Variantes (tres, contra el 4m guardado)

Por ventana del juez (julio: train 201902–05; agosto y septiembre: train 201903–06), todo aprendido solo con el train:

1. **Variables:** las 50 más importantes de un 4m de 1 semilla entrenado en esa ventana (con 602 la logística se
   vuelve inestable y lenta; las 50 primeras concentran casi toda la ganancia del modelo).
2. **Preparación**, porque la logística es sensible a la escala y a los extremos (los árboles no): vacío → mediana del
   train + una columna "estaba vacío" (0/1) para las variables con vacíos; recorte a los percentiles 1 y 99 del train;
   montos con logaritmo con signo, sign(x) · log(1 + |x|), para que un saldo de 50 millones no pese mil veces más
   que uno de 50.000; todo estandarizado (media 0, desvío 1).
3. **Regularización L2** (castiga coeficientes grandes; C chico = más castigo). C ∈ {0,001; 0,01; 0,1; 1}, elegido en
   **validación interna**: train sin su último mes → último mes del train, por ganancia meseta (desempate AUC).
   Julio, agosto y septiembre no se usan para elegir nada.
4. Mismo target y pesos que el 4m: BAJA+1 y BAJA+2 positivas, BAJA+2 pesa 2. Sin undersampling (la logística no lo
   necesita para ser rápida).

Juzgadas contra el 4m (10 semillas pareadas):
- **logistica**: la logística sola (es determinística: la misma predicción en las 10 posiciones).
- **mezcla_90_10**: para cada semilla, 0,9 · rango(4m) + 0,1 · rango(logística), con el rango entre 0 y 1 dentro del mes.
- **mezcla_80_20**: igual con 0,8 / 0,2.
Se mezclan **rangos** y no probabilidades porque las dos escalas no son comparables (la logística con pesos da
probabilidades más extendidas).

## Hipótesis, mecanismo y lo esperable

- **Logística sola:** pierde claramente (esperable −20 M o más): no ve interacciones como "caja de ahorro en 0 *y*
  cuenta en rojo", que es justo lo que separa el borde de la lista.
- **Mezclas:** la hipótesis es que la logística corrige al 4m en algunos clientes del borde. **Autocrítica:** el
  análisis de errores mostró que el 4m y un modelo hecho a medida fallan en los mismos clientes (las bajas que se van
  activas), y la mezcla 4m + sombra perdió −6,2 M porque el segundo modelo era peor. Lo esperable es **empate o
  pérdida**, y con más peso a la logística, peor.

## Juez y regla (la vigente, sin cambios)

Julio, agosto y septiembre 2019. **Mantenido:** gana los 3 meses, media ≥ +1,9 M y Δ top-5000 BAJA+2 medio ≥ −5.
**Empate:** |media| < 1,9 M. **Descartado:** lo demás. Métricas que no deciden: Δ a 3.900, AUC, Δ AUC pareado.
**Tres variantes contra el mismo juez:** si solo una mezcla pasara justo por encima de 1,9 M, se toma como empate
hasta confirmarla en otro mes (probar varias aumenta la chance de un falso positivo).

**Además se reporta** (no decide): correlación de rangos logística–4m, solapamiento de las listas de 4.100 y cuántas
BAJA+2 atrapa cada una que la otra no (si casi no hay, la mezcla no puede sumar); coeficientes más grandes; y
**leverage y distancia de Cook** de la logística de julio (pregunta de KSZ): leverage = qué tan raro es un cliente en
sus variables; Cook = cuánto movería los coeficientes si se lo sacara (leverage × error). Se reporta qué % de la
influencia total concentra el 1 % más influyente y en qué variables son extremos.

## Limitaciones

- La logística depende de cómo se preparan las variables (recorte, log, imputación); se fija una sola preparación
  razonable, no se busca la mejor.
- Las 50 variables salen del 4m: favorece variables útiles para árboles, no necesariamente para una logística.
- No se mira octubre ni 2020. El pipeline no se toca: si una mezcla ganara, sumarla al pipeline es otra decisión
  (también suma tiempo por mes).

## Alternativas consideradas

- **Logística con las 602 variables:** muchas correlacionadas (lags), coeficientes inestables y mucho más lenta.
- **Logística con interacciones armadas** (productos de pares): se acerca a lo que hace el árbol y pierde la gracia
  de ser un modelo distinto.
- **Promediar probabilidades** en vez de rangos: las escalas no son comparables.

## Tiempo estimado

\~10 a 15 min (dos ventanas: armar variables, 1 semilla del 4m para elegir las 50, 5 logísticas por ventana). No
hace falta el control de reproducción: la referencia es el 4m guardado y no se reentrena.

## Resultado (07/12, agregado después de correr)

C elegido en validación interna: 0,1 en julio (meseta 260,5 M) y 0,01 en agosto/septiembre (196,6 M).

| | Julio | Agosto | Septiembre | Media | Δ 3.900 media | Δ AUC media | Δ top-5000 | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| logistica | −55,8 M | −52,2 M | −51,5 M | −53,15 M | −46,57 M | −0,0307 | −52 | **descartado** |
| mezcla_90_10 | −4,4 M | −5,2 M | −6,8 M | −5,46 M | −5,13 M | −0,0009 | −3,3 | **descartado** |
| mezcla_80_20 | −9,5 M | −7,6 M | −10,8 M | −9,29 M | −6,97 M | −0,0024 | −9,7 | **descartado** |

**Parecido con el 4m** (lista de 4.100): correlación de rangos 0,78 / 0,76 / 0,76; listas compartidas 65 / 65 / 64 %.
BAJA+2 que atrapa solo la logística: 23 / 16 / 22; solo el 4m: 69 / 63 / 62; las dos: 317 / 241 / 270. La logística
aporta pocas bajas nuevas y pierde tres veces más: al mezclar, entra más ruido que señal.

**Coeficientes mayores** (julio, variables estandarizadas): Visa_Finiciomora vacío −2,05 (no tener fecha de mora =
tener Visa sin mora → menos chance), ctrx_quarter −1,60 con su lag1 +1,28 (lo que pesa es la **caída** de
transacciones respecto del mes anterior), mpayroll −0,87 (cobrar el sueldo en el banco retiene).

**Leverage y Cook** (julio, 503.521 filas, 87 parámetros): leverage medio 0,00014 (= 87 / 503.521, lo teórico), p99
0,0021, máximo 0,037: ningún cliente domina por ser raro (los recortes 1–99 y el log lo evitan). La influencia sí
está concentrada: el 1 % de clientes con mayor Cook acumula el **91,6 %** de la distancia de Cook total, y el 84,5 %
de ellos son bajas (contra 1,08 % en el total): son las bajas que la logística no esperaba (residuo grande), extremas
en ctarjeta_visa, mcaja_ahorro, consumo Visa, mpasivos_margen, Visa_delinquency y saldo. Para los árboles esto pesa
poco (cortan por orden, no por distancia), así que no sugiere limpiar datos para el 4m.

**Conclusión:** se confirma lo esperado. La logística sola no ve interacciones; mezclada, el 4m ya contiene casi todo
lo que ella ve. Igual que la mezcla con la sombra (−6,2 M): un segundo modelo más débil y parecido resta.
