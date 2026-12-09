# Auto-research del error: conclusiones (09/12/2026)

Plan y reglas: `PROMPT.md` (commit `ce5e444`, antes de correr). Fase 1: `resultados_fase1/conclusiones_fase1.md`.
Iteraciones: `iteraciones.md`, `resultados.tsv`, `resultados.json`. Logs: `log_fase0.txt`, `log_fase1.txt`,
`log_iteraciones.txt`, `log_fase3.txt`. Predicciones (fuera del repo): `C:/Users/keila/datos/errores_autoresearch`.
No se tocó el pipeline ni `HISTORIAL.md`.

## Resultado en una línea

**Nada se mantiene.** Con el estudio a igual puntaje no aparece ninguna señal que el modelo 4m no esté usando, y las
cinco pruebas que salieron de ahí empatan (todas dentro de ±0,8 M de media, margen 2,33 M, ninguna gana los dos meses).

## Fase 0: base (modelo 4m + R1, ventana móvil)

- Control: la base de agosto reproduce exactamente el modelo 4m guardado del juez (diferencia 0).
- Ruido de semillas: otra tanda de 10 semillas mueve la meseta +0,03 M (agosto) y +0,15 M (septiembre): el margen de
  2,33 M (ruido de especificación) está muy por encima del ruido de semillas, como siempre.

## Fase 1: análisis exploratorio del error (junio, julio y rotación de marzo a mayo; ~1.350 bajas perdidas)

- (a) **Falsas alarmas contra bajas atrapadas, a igual puntaje: ninguna variable separa** (la mejor, 0,548).
- (b) **Bajas perdidas contra CONTINUA del borde, a igual puntaje: ninguna** (la mejor, 0,555).
- Lo que separa a una baja perdida de una falsa alarma (ser activa) es justo lo que el modelo usa para ordenarlas; en el
  borde, un activo no es más baja que un CONTINUA activo (hay ~75 CONTINUA por cada baja ahí).
- La mitad de las bajas perdidas están debajo del puesto 15.000: el modelo las ve como clientes normales.
- No existe "persistencia de la alarma": estar en la lista hace 2 meses no cambia la tasa de bajas (8,3 % contra 8,3 %).
- Un modelo chico dedicado al borde: +2,6 M en julio, −2,0 M en junio (ruido).

## Fase 2: pruebas (decide agosto + septiembre, 10 semillas pareadas)

| it | Hipótesis | Agosto | Septiembre | Media | Δ 3.900 | Resultado |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | H1 re-ordenador del borde (segundo modelo en la zona 1–15.000) | −1,72 | +2,42 | +0,35 | +1,65 | empate |
| 2 | H3 peso ×2 a las bajas difíciles (fuera de la lista según el OOF) | +0,79 | −2,37 | −0,79 | −0,55 | empate |
| 3 | H2 peso ×2 a los CONTINUA de la zona (falsas alarmas típicas) | −0,68 | +0,71 | +0,02 | −2,20 | empate |
| 4 | H4 productos cerrados / abiertos (6 columnas) | −1,81 | +0,65 | −0,58 | −0,55 | empate |
| 5 | H5 rojo y vacío crónico en 6 meses (7 columnas) | −0,29 | −1,36 | −0,82 | 0,00 | empate |

Ninguna marca DUDOSO (el AUC no sube en ningún caso: Δ entre −0,0007 y +0,0004).

## Octubre, noviembre y diciembre

Como nada se mantuvo, el vigente final es la base y **no hay nada que confirmar en octubre** (regla fijada antes). Se
miró una vez, solo para describir la base y sus errores (`fase3_base_oct_dic.csv`):

| Mes | BAJA+2 | AUC | Meseta | TP | FP | BAJA+1 en la lista | FN cerca | FN lejos | Recall de la lista |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 201906 | 589 | 0,922 | 257,6 M | 339 | 3.296 | 465 | 134 | 116 | 0,58 |
| 201907 | 656 | 0,913 | 312,7 M | 386 | 3.313 | 401 | 143 | 127 | 0,59 |
| 201908 | 543 | 0,914 | 222,6 M | 304 | 3.340 | 456 | 121 | 118 | 0,56 |
| 201909 | 615 | 0,915 | 262,2 M | 339 | 3.387 | 374 | 140 | 136 | 0,55 |
| **201910** | 632 | 0,922 | 292,0 M | 368 | 3.327 | 405 | 142 | 122 | 0,58 |
| 201911 | 791 | 0,928 | 396,7 M | 446 | 3.222 | 432 | 193 | 152 | 0,56 |
| 201912 | 601 | 0,941 | 300,9 M | 379 | 3.180 | 541 | 124 | 98 | 0,63 |

La estructura del error es la misma en los siete meses: ~57 % de las bajas en la lista, ~3.300 falsas alarmas, ~45 %
de las perdidas "lejos". No es un problema de un mes: es el techo de lo que estas variables permiten.

## Conclusión honesta

1. **El modelo 4m está en el límite de la información de estos datos** para el borde de la lista. Ya lo sugería el
   análisis del 07/12; ahora está medido de la forma correcta (a igual puntaje) y probado con cinco mecanismos
   distintos: un segundo modelo, dos esquemas de pesos y dos familias de variables nuevas.
2. Las falsas alarmas y las bajas atrapadas son, para el banco, el mismo cliente: apagado y en rojo. Qué hace que uno
   se vaya y el otro no **no está en los datos mensuales** (puede estar en hechos del mes siguiente, en información de
   días, en contacto con el banco o en ofertas de la competencia).
3. **Para el pipeline: no cambia nada.** Ninguna de las cinco ideas justifica el costo (H1 tarda el doble).
4. Para la defensa: "estudiamos los errores con el método correcto (a igual puntaje, en meses separados de los que
   deciden), armamos hipótesis desde ahí y ninguna mejora: el modelo ya extrae lo que los datos tienen".

## Limitaciones

- Decidir con 2 meses es menos firme que con 3; pero ningún resultado quedó cerca del margen (el mejor, +0,35 M).
- Junio y julio tienen ~140 FN cerca por mes: un patrón de un subgrupo chico (menos de ~50 bajas) no se puede ver.
- H1–H3 usan un OOF de 3 semillas; con más semillas el segundo modelo podría ser algo menos ruidoso, pero el estudio
  (que usó la rotación completa) tampoco mostró señal.
