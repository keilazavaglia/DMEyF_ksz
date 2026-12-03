# Reparar variables rotas en 202006–09 (plan fijado el 03/12/2026, ANTES de correr)

**Exploratorio 2020: no decide nada del pipeline.** Si algo promete, recién ahí se juzga con la regla de
2019 (julio + agosto + septiembre, margen 1,9 M) y con una rotura inducida en 2019.

## Hipótesis y mecanismo
Reparar las rotas con el valor del mismo cliente en el mes anterior le gana a dejarlas como vienen (73) y a
pasarlas a vacío. Una rota daña tres veces: en el mes roto (0 en todos), en los lags/deltas de m+1 y m+2
(un "−100 %" que parece un cliente que se apaga) y en el train cuando ese mes entra en la ventana. Se repara
la historia **antes** de armar lags y deltas, así los tres daños se tapan juntos.

## Detector (congelado, calibrado solo con 2019: `diagnostico.py`)
Rota en m si el % de clientes con valor distinto de 0 cae a < 2 % de su nivel normal (mediana de los
últimos 6 meses sanos anteriores a m) y ese nivel equivale a ≥ 1.000 clientes. Solo usa meses anteriores.
*Contaminación declarada:* una primera pasada del diagnóstico miró 201901–202009 (`descartado_vio_2020/`).
El único umbral tocado al ver 2020 (mínimo 200 clientes) se revirtió a 1.000.

## Variantes (sobre el 73 del ensayo; una cosa cambia por vez)
| Variante | Rota | Cliente sin mes anterior | Indicador 0/1 por variable |
|---|---|---|---|
| 73 | como viene (listas guardadas del ensayo) | — | — |
| V0 | vacío | — | no |
| R1 | mes anterior | vacío | no |
| R2 | mes anterior | vacío | sí (`rep_<var>`, con sus lags) |
| R3 | mes anterior | mediana de la variable en m−1 | no |
| R4 | mes anterior | mediana de la variable en m−1 | sí |

Rota también en m−1: se copia el m−1 ya reparado (encadenado) hasta 3 meses seguidos; después, vacío.
Mismo modelo que el ensayo: hiperparámetros de la 7, 400 árboles, peso 2 a BAJA+2, r = 0,1, ventana
m−5..m−2, 10 semillas (100–109). **Control:** "sin reparar" en 202006 tiene que reproducir el ensayo.

## Meses
202006 (rotas en el mes), 202007 (en el lag 1), 202008 (lag 2 y train), 202009 (train).

## Lectura (fijada ahora)
Métricas por mes contra el 73: ganancia con corte fijo 3.900, ganancia meseta y AUC.
- **Prometedora:** gana en 202006 (corte fijo 3.900), la media de 06–09 es ≥ +1,6 M (2σ/√4, con el σ de
  especificación de 2019 ≈ 1,65 M) y el AUC medio no baja.
- Entre variantes: mes anterior contra vacío = R1 − V0; indicador = R2 − R1 y R4 − R3; mediana = R3 − R1.
  Mismo margen de 1,6 M en la media. Si empatan, se prefiere lo más simple (sin indicador, vacío).

## Limitaciones
Un solo episodio de rotura, en plena pandemia; 202008–09 se miden fuera de secuencia; el indicador es
constante dentro del mes (casi un "número de mes"); los clientes sin mes anterior son pocos (mediana vs
vacío casi no se puede medir); muchas comparaciones contra un mismo margen.

Costo: ~21 min por variante (4 meses × ~5,3 min) + 5 min de control ≈ 1 h 50 min, de a una, en segundo plano.
