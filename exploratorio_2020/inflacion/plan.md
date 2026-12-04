# Inflación sobre el 73 + R1 en 2020 (plan fijado el 04/12/2026, ANTES de correr)

> **EXPLORATORIO ("medio trampa"):** usa 2020, el año de la prueba. No cambia el pipeline ni el ensayo
> oficial. Pedido de KSZ (04/12): "probar las tres como extra en 2020 a ver qué pasa"; el diseño quedó
> a criterio de Claude.

## Antecedente

En 2019 (sobre el 69, julio y septiembre, 5 semillas; `auto_research/inflacion/resumen.md`): (a) mediana
del mes empató (−1,8 M), (b) percentil −6,6 M y (c) IPC −2,6 M, descartadas. El modelo ya maneja la
inflación con los deltas en %.

## Hipótesis y mecanismo

1. **Inflación.** Con montos nominales, un mismo saldo "vale" distinto en el train (m−5..m−2) que en el mes
   a predecir, y los cortes de los árboles quedan corridos. Corregir alinea las escalas.
2. **Shock de pandemia (lo nuevo de 2020).** En 202004–05 los consumos cayeron de golpe por la cuarentena.
   (a) y (b) normalizan **cualquier** cambio de nivel del mes (inflación o shock); (c) solo la inflación.
   Si (a)/(b) ganan en 202004–05 y (c) no, el efecto es del shock, no de la inflación.

**Aviso sobre la pregunta "¿crece con la inflación?":** la inflación mensual de 2020 (1,5 % a 3,3 %) fue
**menor** que la de los meses de 2019 ya probados (2,2 % a 5,9 %). Inflación acumulada entre el train y el
mes a predecir (índice de m−1 contra el de m−6): 2019 julio ≈ 19 %, septiembre ≈ 16 %; 2020 abril ≈ 17 %,
mayo ≈ 14 %, y de junio a septiembre ≈ 10–11 %. O sea: 2020 no tiene más inflación que lo ya probado, y
dentro de 2020 va **bajando**. Si el efecto fuera de la inflación, la diferencia contra el nominal debería
achicarse de abril a septiembre; si fuera del shock, concentrarse en abril–mayo en (a)/(b) y no en (c).

## Qué se compara

- **Referencia:** 73 + R1 nominal (`rotas_reparar`, R1), 10 semillas (100–109), ventana m−5..m−2.
  202006–09 ya están guardados; 202004–05 se corren.
- **Variantes** (una sola modificación cada una, misma semilla, pareadas): (a) monto ÷ mediana del mes,
  (b) percentil dentro del mes, (c) monto ÷ IPC de m−1 (serie extendida a 202008, tabla abajo).
  Orden: R1 → transformación → lags y deltas.
- **Meses:** 202004 a 202009 (6). Abril y mayo entran por el shock; 202008–09 fuera de secuencia, como en
  el resto del exploratorio.
- **Control:** "nominal" en 202006 con este script debe reproducir el R1 guardado (diferencia ≤ 1e−9);
  si no, se frena todo.

## Regla de decisión (por variante, contra el 73 + R1 nominal)

Métrica principal: ganancia con corte fijo 3.900. Se anotan también meseta, AUC y BAJA+2 en los primeros 5.000.
- **Mejora:** media de los 6 meses ≥ +1,6 M, gana en al menos 4 de 6 meses y el AUC medio no baja.
- **Empate:** |media| < 1,6 M.
- **Pierde:** media ≤ −1,6 M, o media ≥ +1,6 M sin cumplir lo demás.
- 1,6 M es el margen de `rotas_reparar` (4 meses, ruido de un mes ≈ ±3,3 M); con 6 meses es conservador.
- **Lectura descriptiva, no decide:** Δ por mes junto a la inflación de la ventana; abril–mayo contra
  junio–septiembre para el shock. Con 6 puntos no se concluye tendencia.

## Alternativas consideradas

| Opción | Corridas (≈ 7,5 min) | Tiempo | Por qué no / por qué sí |
|---|---|---|---|
| **Elegida: 202004–09, (a)(b)(c), 10 semillas** | 21 (control 1 + nominal 2 + 18) | **≈ 2 h 40** | Incluye el shock de abril–mayo, la única novedad de 2020 frente a 2019 |
| Solo 202006–09 | 13 (control + 12) | ≈ 1 h 40 | No toca el shock; repite la situación de 2019 con menos inflación |
| Sin (b) | 15 | ≈ 1 h 55 | (b) perdió −6,6 M en 2019 y borra la magnitud; pero KSZ pidió las tres |
| 5 semillas | ~21 más chicas | ≈ 1 h 30 | Hay que re-correr el nominal (las guardadas son de 10); más ruido |

Orden de corrida: control, nominal, (a), (c), (b). Si hay que cortar, lo más informativo ya está.

## Limitaciones y autocrítica

- Seis meses de un solo año, uno con 43 variables rotas (202006, reparado con R1); tres variantes contra un
  mismo margen: alguna puede pasarlo por azar.
- Shock y inflación están mezclados en el tiempo: el diseño los separa solo por el contraste (a)/(b) vs (c).
- El IPC de 201910–202008 sale de notas de prensa con el dato del INDEC (abajo); si hubiera un error de
  0,1 punto, en (c) mueve la escala menos de 0,1 % y no cambia el ranking de los árboles de forma apreciable.
- Los hiperparámetros del 73 se buscaron con montos nominales: una variante transformada parte en desventaja
  (igual que en 2019).
- Usa 2020: aunque saliera "mejora", no alcanza para el pipeline sin confirmarlo en 2019.

## IPC usado en (c) (variación mensual, nivel general nacional, INDEC)

201901–201909: los de `auto_research/inflacion/plan.md`. Nuevos: 201910 3,3 %; 201911 4,3 %; 201912 3,7 %;
202001 2,3 %; 202002 2,0 %; 202003 3,3 %; 202004 1,5 %; 202005 1,5 %; 202006 2,2 %; 202007 1,9 %;
202008 2,7 %. Controles: 2019 completo da 53,8 % (INDEC: 53,8 %); enero–agosto 2020 da 18,8 % (INDEC:
18,9 %, redondeo). Fuentes con el dato del INDEC: informes reproducidos en
https://cdn1.eldia.com/052020/1589527750005.pdf (abril), https://cdn1.eldia.com/092020/1600284684878.pdf
(agosto), https://cdn1.eldia.com/102020/1602740957570.pdf (septiembre). Los demás meses son los publicados
por el INDEC, controlados con los acumulados.

## Costo

≈ 2 h 40 en la PC, en segundo plano, de a una corrida (nada en paralelo). Medición después: segundos.
Predicciones en `C:/Users/keila/datos/inflacion_2020/` (fuera de OneDrive). No se modifica la historia.
