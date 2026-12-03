> **EXPLORATORIO ("medio trampa", KSZ 03/12):** usa 2020, que es el año de la prueba. No cambia la receta del pipeline ni el ensayo oficial (registro y resultados/ quedan intactos).

# Prueba de reglas de corte sobre el ensayo 2020 (fijada el 03/12/2026, ANTES de mirar resultados)

Pedido de KSZ: probar un corte alternativo al fijo de 3.900, que reaccione si las bajas cambian mucho
(por ejemplo, si se duplican como en la competencia 1, donde el mejor corte fue 11.500).

## Qué se usa

Las probabilidades ya guardadas del ensayo (no se reentrena nada): `listas/principal_<m>.csv` y
`listas/sombra_<m>.csv`, 202001 a 202009, 73 y sombra con 10 semillas. La clase es la del oráculo (que
coincidió al peso con la del pipeline). Cada regla, al cortar el mes m, usa SOLO listas con clase conocida
en ese momento: m−2 y anteriores (las de 202001 en adelante; antes no hay listas del ensayo).

## Reglas (una por fila; N = cantidad de envíos del mes m)

| Regla | Cómo elige N para el mes m |
|---|---|
| F. Fijo | N = 3.900 (el corte actual del pipeline) |
| A. Último óptimo | N = N óptimo de la lista m−2 (lo que usó el ensayo) |
| S. Suavizado | N = mediana de los N óptimos de las listas m−2, m−3 y m−4 que existan |
| P. Probabilidad | umbral = probabilidad del cliente en la posición N óptimo de la lista m−2; N = clientes de m con probabilidad ≥ umbral |
| PS. Probabilidad suavizada | igual que P, con la mediana de los umbrales de m−2, m−3 y m−4 que existan |
| PS+. Prob. suavizada con piso y techo | PS limitado a [2.000, 12.000] (el techo deja duplicar; 11.500 fue el mejor de la comp. 1) |

## Meses que se comparan y juez

- Meses m = 202003 a 202009 (en 202001 y 202002 no hay listas m−2 del ensayo). 202008 y 202009 se
  miden con el oráculo (fuera de secuencia), igual que en el resumen.
- Para cada regla y mes: N elegido, N óptimo a posteriori, ganancia y ganancia / mejor corte posible.
- Juez, por estrategia (principal y sombra por separado): **suma de ganancia de los 7 meses** y **peor
  mes en ganancia / mejor corte** (robustez). Una regla le gana al fijo si mejora la suma en ≥ 2 % y su
  peor mes no es peor que el del fijo. Empate si la suma difiere < 2 %.
- Se mira principal y sombra: una regla que gana en una sola de las dos se informa como "no confirmada".

## Limitaciones (anotadas antes)

7 meses, uno muy atípico (202002, con 213 BAJA+2). Ningún mes del ensayo tiene el doble de bajas, así que
esto NO prueba la reacción a una duplicación: eso se razona aparte (ver resumen).
