# Modelo solo con bajas + 73: resultado (03/12/2026)

Plan: `plan.md` (commits 4174682 y 50b43d0, antes de correr). Números: `etapa1.json`, `etapa1b.json`, logs.

## Etapa 1: separar BAJA+2 de BAJA+1 (bajas de 201903–06, dejar un mes afuera)
~1.250–1.470 bajas por mes, 43–53 % BAJA+2.
| Modelo | AUC medio | Por pliegue (mar/abr/may/jun) | Receta |
|---|---|---|---|
| LightGBM (ganador) | **0,701** | 0,721 / 0,700 / 0,680 / 0,704 | 5 hojas, lr 0,0215, min_data 23, ff 0,23, 200 árboles |
| Random Forest (60 variables por pliegue) | 0,694 | 0,709 / 0,688 / 0,670 / 0,710 | max_depth 6, min_samples_leaf 19, max_features 0,35 |
| Receta de la it 30 (intento 0) | 0,680 | | 15 hojas, lr 0,05 |
Gana LightGBM (el RF no lo supera). Pasa el corte (≥ 0,60): el modelo separa algo, pero poco (AUC 0,70).
Los dos ganadores son árboles muy chicos (5 hojas; profundidad 6): con ~4.000 filas no hay para más.

## Etapa 1b: exponente a en 201906 (73 y modelo de bajas entrenados con 201903–04)
| a | 0 (el 73 solo) | 0,25 | 0,5 | 0,75 | 1 (producto, como la it 30) |
|---|---|---|---|---|---|
| Ganancia meseta | **243,25 M** | 242,57 | 242,19 | 242,27 | 241,16 |

**Gana a = 0 → corte fijado: se frena.** No se corrió la etapa 2 (julio–septiembre no se miraron).

## Lectura
- Cualquier peso que se le dé al modelo de bajas baja la ganancia, y más cuanto más peso (−2,1 M con el producto).
  Coincide con la it 30 (−12,3 M) y con el otro grupo (−9 M), ahora con el modelo ajustado y un exponente suave.
- Por qué: AUC 0,70 entre bajas es poco para reordenar un tope donde el 73 ya ordena bien; y el modelo de bajas se
  aplica a todos los clientes aunque solo aprendió de bajas, así que mueve a los CONTINUA sin criterio.
- Junto con BAJA+1 con menos peso (pierde julio): separar BAJA+1 de BAJA+2 no paga en este modelo.
- Alternativa anotada (no corrida): "estilo ganador", BAJA+2 contra CONTINUA reordenando solo el top del 73.
- Nada cambia en el pipeline. Octubre no se miró.
