# Fase 1: análisis exploratorio del error (09/12/2026)

Log: `log_fase1.txt`. Tablas: `grupos.csv`, `auc_condicional.csv`, `patrones.csv`, `modelo_chico.json`,
`persistencia.csv`. Meses: 201906 y 201907 (reales) + 201903–05 (rotación). Agosto a octubre no se leyeron.

## Cuántos errores hay (lista de 4.100, por mes)

| Mes | TP | FP | BAJA+1 en la zona | FN cerca (4.101–15.000) | FN lejos | CONT borde |
| --- | --- | --- | --- | --- | --- | --- |
| 201906 | 339 | 3.296 | 594 | 134 | 116 | 10.637 |
| 201907 | 386 | 3.313 | 526 | 143 | 127 | 10.632 |
| Rotación (3 meses) | 1.175 | 9.695 | 1.837 | 464 | 368 | 31.829 |

Juntando todo: 741 FN cerca y 1.354 FN en total (~1.350 bajas perdidas, más de las ~1.000 previstas).
Puntaje mediano: TP 0,78 · FP 0,50 · FN cerca 0,20 · CONT borde 0,15 · FN lejos 0,02.
**La mitad de las bajas perdidas están "lejos"** (debajo del puesto 15.000, puntaje 0,02): esas el modelo
las ve como clientes normales; ningún reordenamiento del borde las puede rescatar.

## Lo que se encontró, con los criterios fijados antes

1. **C1 (TP contra FP, a igual puntaje): ninguna variable pasa.** La más fuerte es el saldo total (AUC condicional
   0,452, o sea 0,548 hacia el otro lado). Las 17 candidatas nuevas tampoco (máximo 0,541). **Respuesta a la pregunta
   (a):** dentro de la lista, a igual puntaje, una falsa alarma y una baja atrapada son indistinguibles con estos datos.
2. **C3 (FN cerca contra CONTINUA del borde, a igual puntaje): ninguna variable pasa** (máximo 0,555,
   transacciones de hace 2 meses). Las candidatas nuevas: productos cerrados 0,536, sin consumo 0,539.
3. **C2 (FN cerca contra FP): 92 variables pasan, pero no es información nueva.** Las FN son activas
   (transacciones 0,64, consumo Visa 0,63, más productos 0,62, menos meses sin consumo 0,40) y las FP apagadas.
   Como los dos grupos están en zonas distintas de la lista, "a igual puntaje" acá compara el fondo de la lista con
   el borde: lo que aparece es **por qué el modelo puso a cada uno donde lo puso**. Y la C3 muestra que subir a los
   activos no sirve: a igual puntaje, un activo del borde no es más baja que un CONTINUA del borde. Subir las FN
   activas subiría también a unos 75 CONTINUA del borde por cada baja (10.600 contra 140 por mes).
4. **Modelo chico en la zona (puntaje + variables): no hay información explotable.** Δ AUC −0,006 en junio y
   +0,013 en julio (criterio: ≥ +0,01 en los dos). Reordenar la zona con la mezcla: −2,0 M en junio, +2,6 M en julio.
   Signo cambiado entre meses = ruido.
5. **Persistencia de la alarma: no existe.** De las listas de junio y julio, la mitad ya estaba en la lista dos meses
   antes, y la tasa de BAJA+2 es la misma (8,3 % contra 8,3 % en junio; 9,3 % contra 9,7 % en julio). H6 se descarta
   sin entrenar.

## Lectura

Se confirma y se precisa lo del 07/12: el modelo usa ya todo lo que estas variables dicen sobre el borde. Lo nuevo:
1. la comparación **a igual puntaje** (la correcta para "¿qué le falta al modelo?") da efectos de 0,05 como mucho;
2. ni mirar 6 meses atrás (rojo y vacío crónico, volatilidad) ni contar productos cerrados agrega algo;
3. el "intercambio" FP ↔ FN no tiene una señal que lo guíe: lo que diferencia a una FN de una FP es justamente
   lo que el modelo ya usa para ordenarlas.

## Consecuencia para la Fase 2

Ninguna hipótesis tiene señal que pase el criterio. Siguiendo el plan, se corren igual, **con expectativa de empate**,
en este orden (de más a menos señal débil): H1 re-ordenador del borde (+2,6 M en julio, −2,0 M en junio),
H3 peso a las bajas difíciles, H2 peso a las falsas alarmas, H4 productos cerrados (0,536 en C3), H5 rojo y vacío
crónico (solo aparece en C2). H6 (persistencia) no se corre.
