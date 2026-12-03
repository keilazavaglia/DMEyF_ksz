> **EXPLORATORIO ("medio trampa", KSZ 03/12):** usa 2020, que es el año de la prueba. No cambia la receta del pipeline ni el ensayo oficial (registro y resultados/ quedan intactos).

# Reglas de corte en el ensayo 2020: resultado (03/12/2026)

Reglas y juez fijados antes en `reglas.md` (commit previo). Datos: `resultados_cortes.csv` (local, ignorado por git).
Meses 202003–202009, probabilidades ya guardadas (73 y sombra, 10 semillas); no se reentrenó nada.

| Regla | Principal: suma 7 meses (M) / vs fijo / peor mes | Sombra: suma / vs fijo / peor mes | Veredicto |
|---|---|---|---|
| F. Fijo 3.900 | 1.255,7 / — / 89 % | 1.198,5 / — / 90 % | referencia |
| S. Suavizado (mediana N óptimo m−2..m−4) | 1.220,4 / −2,8 % / 89 % | 1.167,8 / −2,6 % / 87 % | pierde poco |
| A. Último óptimo (lo del ensayo) | 1.186,1 / −5,5 % / 72 % | 1.147,1 / −4,3 % / 75 % | pierde |
| PS+. Prob. suavizada, piso 2.000 y techo 12.000 | 1.173,8 / −6,5 % / 85 % | 1.156,5 / −3,5 % / 87 % | pierde |
| PS. Prob. suavizada | 1.160,5 / −7,6 % / 80 % | 1.156,5 / −3,5 % / 87 % | pierde |
| P. Probabilidad (umbral de m−2) | 1.071,0 / −14,7 % / 70 % | 999,2 / −16,6 % / 43 % | pierde mucho |

(peor mes = ganancia / mejor corte posible de ese mes, el peor de los 7)

## Lectura

1. **El fijo de 3.900 gana en las dos estrategias.** En 2020 el N óptimo anduvo entre 2.400 y 5.250 y 3.900
   cae en el medio: el fijo nunca queda muy lejos. Ninguna regla adaptativa superó el umbral de +2 %.
2. **El suavizado pierde poco (−2,6 a −2,8 %)** y tiene el mismo peor mes que el fijo: es el costo de
   "seguir" a meses raros (202002) con 2 a 4 meses de atraso.
3. **El corte por probabilidad reacciona, pero a todo**: en 202006 (47 variables rotas) las probabilidades
   se inflaron y la regla P mandó 9.694 (principal) y 12.714 (sombra) envíos, con N óptimo ~4.000: perdió
   30 % y 57 % de esa lista. El piso y techo no lo evita, porque 12.000 deja pasar casi todo.
4. **Lo que esta prueba NO dice:** ningún mes del ensayo tiene el doble de bajas, así que no mide la reacción
   a una duplicación (la preocupación de KSZ). Ahí el fijo sí fallaría, y el suavizado seguiría al cambio
   con 2 a 4 meses de atraso (la clase se conoce 2 meses después).

## Propuesta (para decidir; no probada acá)

Fijo 3.900 como corte, y **en el reporte una alarma**: si el N óptimo medido de m−2 queda fuera de
[0,5 × 3.900; 2 × 3.900] (1.950 a 7.800) dos meses seguidos, el corte pasa al suavizado. En 2020 esa alarma
no se habría disparado nunca (un solo mes fuera, 202002), así que da lo mismo que el fijo en este ensayo y
reacciona si las bajas se duplican de verdad. Costo en tiempo: ninguno (se calcula sobre las predicciones).
