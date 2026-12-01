# Ensayo estricto 2020: resumen (01/12/2026)

Configuración congelada (commit 620f046): principal = iteración 73, sombra = baseline (it. 0) + montos / mediana
del mes, 10 semillas (100–109) en las dos. Corte: N óptimo de la última lista medida (5.000 al principio).
Detalle: `resumen_listas.csv`, `diferencia_principal_sombra.csv`, `tiempos_y_controles.csv`, `reporte_pipeline.csv`.

## Criterios operativos (A): aprobados

| Criterio | Resultado |
|---|---|
| Tiempo por vuelta (PC de KSZ) | 8,7 a 9,0 min en las 9 vueltas (principal ~5,3 min, sombra ~3,4 min) |
| Cada archivo una sola vez | Sí: en cada vuelta los meses anteriores de input/ se ignoraron |
| Formato de churn_<m>.csv | Sin problemas en los 9 meses |
| Ganancia del pipeline = oráculo | Coincide al peso en los 7 meses medidos dentro de la secuencia, en las dos estrategias |

## Listas (ganancia en M; real/ideal = ganancia / (BAJA+2 del mes × 1,0725 M))

| Mes | BAJA+2 | Principal: envíos / ganancia / real-ideal / real-mejor corte / AUC | Sombra: ganancia / real-ideal / AUC | Princ − sombra |
|---|---|---|---|---|
| 202001 | 521 | 5000 / 253,0 / 45 % / 95 % / 0,941 | 250,8 / 45 % / 0,940 | +2,2 |
| 202002 | 213 | 5000 / 8,8 / 4 % / **14 %** / 0,951 | 6,6 / 3 % / 0,939 | +2,2 |
| 202003 | 398 | 3575 / 165,7 / 39 % / 97 % / 0,943 | 164,3 / 38 % / 0,945 | +1,4 |
| 202004 | 524 | 1812 / 132,8 / 24 % / **72 %** / 0,931 | 136,5 / 24 % / 0,932 | −3,7 |
| 202005 | 566 | 3073 / 227,9 / 38 % / 93 % / 0,936 | 228,3 / 38 % / 0,937 | −0,4 |
| 202006 | 610 | 5251 / 259,3 / 40 % / 94 % / 0,920 | 226,2 / 35 % / 0,904 | **+33,1** |
| 202007 | 541 | 3981 / 187,5 / 32 % / 98 % / 0,914 | 191,3 / 33 % / 0,915 | −3,8 |
| 202008* | 434 | 3885 / 100,0 / 21 % / 96 % / 0,895 | 89,8 / 19 % / 0,897 | +10,2 |
| 202009* | 531 | 3573 / 112,9 / 20 % / 95 % / 0,911 | 110,7 / 19 % / 0,911 | +2,2 |

\* Fuera de secuencia: su clase se conoce recién con 202010–11; se midió después con el oráculo.

## Alarmas (B)

- **202002: ganancia real = 14 % de la mejor posible** (< 50 %). No es el modelo (AUC 0,951, el más alto):
  ese mes tuvo 213 BAJA+2, menos de la mitad de lo normal, y el corte heredado (5.000) quedó enorme.
- La alarma "la principal pierde los 3 meses de la fase 2" no se activó (pierde 07 por 3,8 M, gana 08 y 09).

## Lectura

1. **El pipeline funciona como en clase**: tiempos holgados, un procesamiento por archivo, medición exacta.
2. **El corte por "N óptimo del mes medido" es frágil.** El mes raro (202002, N óptimo 1.812) se copió como
   corte de 202004 y ahí se perdió ~28 % de la ganancia posible (recall 32 %). El orden era bueno (AUC 0,93);
   el problema fue el corte. Para el pipeline real conviene suavizarlo (por ejemplo, mediana de los últimos
   3 N óptimos, o límites mínimo y máximo). No se cambió acá porque el ensayo es estricto.
3. **202006 llega con 47 variables rotas** (todo en 0 o vacío: transacciones, cajas, homebanking, cheques,
   rentabilidad...). El detector las marcó. En esa lista la principal le ganó a la sombra por 33 M: la
   sombra, que usa los montos en pesos del mes divididos por la mediana, sufrió más. Desde ahí el AUC de las
   dos baja (0,94 → 0,90–0,91), porque 202006 entra en los lags y en el entrenamiento de los meses siguientes.
4. **Principal contra sombra**: la principal gana 6 de 9 meses; salvo 202006 y 202008, las diferencias son de
   ±4 M, del orden del ruido medido en 2019. La corrección por inflación no mostró ventaja en 2020.
5. **La ganancia en pesos engaña entre meses**: de 253 M (202001) a 9 M (202002) con el mismo modelo. Lo
   comparable es real/ideal (45 % → 20 %) y AUC: en 2020 el modelo pierde capacidad hacia el segundo semestre.

## Limitaciones

Una corrida por mes, 7 meses medidos en secuencia; 2020 es un año atípico (pandemia, 202006 roto). No sirve
para elegir modelo y no se usó para eso.
