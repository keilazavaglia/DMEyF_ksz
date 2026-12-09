# Pruebas que subieron el AUC pero no la ganancia (revisión sin correr, 09/12/2026)

Pedido 4 de KSZ. Fuentes: `auto_research/resultados.tsv` (auto-research, juez 201908, 1 mes) y los
`resultado.json` de las pruebas con el juez de 3 meses (`delta_auc_media`, AUC de la predicción promedio de las
10 semillas). Nada se corrió.

## Con el juez de 3 meses (contra el 73 o el modelo 4m)

Ruido de referencia: el desvío entre semillas del Δ AUC pareado ronda 0,0005–0,0007.

| Prueba | Δ AUC medio | Δ ganancia meseta media | Resultado |
|---|---|---|---|
| Optuna ventana larga (5–7 meses) | +0,0022 | −3,10 M | descartado |
| Ventana de 6 meses (re-chequeo 4m) | +0,0014 | −0,87 M | empate |
| Tendencia de 9 variables (re-chequeo 4m) | +0,0013 | −1,72 M | empate |
| Tendencia (contra el 73, 04/12) | +0,0013 (sep +0,0026) | −2,3 M | descartado |
| Recencia y máximos | +0,0008 | +1,55 M | empate |
| Optuna 4 meses (el modelo 4m contra el 73) | +0,0004 | −0,55 M | empate |
| Deltas de todas / delta 1 del resto | +0,0002 / +0,0004 | −1,57 / +0,33 M | empate |

Ninguna quedó DUDOSA (la marca exige que el AUC suba más de 2 desvíos en los 3 meses).

## En el auto-research (un mes, 201908, 1 semilla: más ruidoso)

Más meses de train (it. 3: +0,0017 / −1,8 M; it. 13: +0,0013 / −0,5 M; it. 33: +0,0018 / −4,1 M), eventos 0/1 de
abandono (it. 36: +0,0012 / −3,5 M), versión trimestral de deltas (it. 31: +0,0007 / −3,0 M), tendencia por
regresión (it. 43: +0,0007 / −0,4 M). Hay 20 iteraciones con AUC arriba y ganancia abajo o igual.

## El patrón

Casi todo lo que sube el AUC sin subir la ganancia es **más historia**: más meses de train, tendencias,
ventanas largas. Eso ayuda a ordenar a la masa de clientes, pero no a los primeros ~4.100 de la lista.

## Por qué pueden diferir

- **El AUC mide todo el orden.** Es la probabilidad de que una BAJA+2 elegida al azar quede arriba de un
  no-BAJA+2 elegido al azar. Cuenta igual subir una baja del puesto 90.000 al 60.000 que del 5.000 al 3.000.
- **La ganancia mira solo la punta.** Se estimula a ~4.100 de ~165.000 clientes (2,5 %). Lo que pasa debajo del
  corte no cambia ni un peso. Una mejora del orden en el medio de la lista sube el AUC y deja la ganancia igual.
- **Ejemplo concreto (tendencia, 04/12):** en septiembre el AUC subió +0,0026 (4 desvíos, real), pero las bajas
  que subieron estaban entre los puestos 3.000 y 5.000 y más abajo: alrededor del corte la diferencia era de
  ±1–2 BAJA+2 y cambiaba de signo.
- **Qué aprende cada cosa:** más historia enseña patrones lentos y generales (un cliente que se va apagando),
  que distinguen "riesgo medio" de "riesgo bajo". La punta de la lista son clientes que ya muestran señales claras
  en el último mes, y ahí el modelo ya acierta; la historia agrega poco.
- **Escala:** +0,001 de AUC es un cambio chico en el orden de 165.000 clientes. En la punta, una sola BAJA+2 más
  vale 1,07 M y cada error cuesta 27.500, así que la ganancia es mucho más ruidosa que el AUC.

## Qué sirve de esto

- El AUC sirve como **segunda señal** (la marca DUDOSO), no para decidir: la plata está en la punta.
- Si alguna vez interesa ordenar bien a toda la cartera (por ejemplo, una campaña más grande o con otro costo),
  las variantes de "más historia" serían las primeras a mirar.
- Para mirar la punta directo hay métricas más alineadas con la ganancia: precisión en los primeros 4.000 o el
  AUC parcial (solo el tramo de arriba de la curva). Ya informamos precisión y recall a 3.900.
