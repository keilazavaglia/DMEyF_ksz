# Exploratorio 2020 (y 2021): conclusiones

> **Qué es esta carpeta.** Todo lo que sale de mirar los meses de 2020 en adelante, que es el año de la
> prueba ("medio trampa", KSZ 03/12/2026). Está separado de lo oficial: `ensayo_2020/registro.md`,
> `ensayo_2020/resultados/` y la receta del pipeline **no se tocan desde acá**.
> **Nada de esto se implementa en el pipeline**: al final, KSZ decide qué pasa (si pasa algo).

Formato de cada entrada: qué se probó, regla fijada de antemano, resultado, limitaciones y si cambiaría
el pipeline.

| # | Hallazgo | ¿Cambia el pipeline? |
|---|---|---|
| 1 | Reglas de corte 202003–202009: gana el fijo 3.900 | No |
| 2 | Reparar rotas con el mes anterior (R1): +3,6 M de media en 202006–09; vacío pierde −4,1 M | No todavía: falta juzgarlo con 2019 |
| 3 | Rotura inducida de 2 variables en 2019 (k = 1 a 4 meses): pierde menos que el ruido, no alcanza para medir el encadenado | No |

---

## 1. Reglas de corte en 2020 (03/12/2026) — carpeta `cortes/`

**Qué se probó.** Si un corte que se adapta (al N óptimo o a la probabilidad de meses anteriores) le gana
al fijo de 3.900 envíos. Sobre las probabilidades ya guardadas del ensayo (73 y sombra, 10 semillas), sin
reentrenar. Meses 202003 a 202009. Cada regla usa solo lo que se conoce en ese momento (clase de m−2 y
anteriores). Detalle en `cortes/reglas.md`; script `cortes/comparar_cortes.py`.

**Regla fijada antes** (`cortes/reglas.md`, commit 3314343, antes de mirar resultados). Juez por
estrategia: suma de ganancia de los 7 meses y peor mes (ganancia / mejor corte posible). Una regla le gana
al fijo si mejora la suma en ≥ 2 % y su peor mes no es peor. Debe ganar en principal **y** en sombra.

**Resultado** (`cortes/resultado.md`). Ganó el fijo 3.900 en las dos estrategias. Contra el fijo
(principal / sombra):

| Regla | Diferencia en la suma |
|---|---|
| S. Suavizado (mediana del N óptimo de m−2, m−3, m−4) | −2,8 % / −2,6 % |
| A. Último óptimo (lo que usó el ensayo) | −5,5 % / −4,3 % |
| PS+. Probabilidad suavizada con piso 2.000 y techo 12.000 | −6,5 % / −3,5 % |
| P. Probabilidad (umbral de m−2) | −14,7 % / −16,6 % |

- El N óptimo de 2020 anduvo entre 2.400 y 5.250; 3.900 cae en el medio, así que el fijo nunca queda lejos.
- El corte por probabilidad reacciona a todo: en 202006, con 47 variables rotas, las probabilidades se
  inflaron y mandó 9.700 (principal) y 12.700 (sombra) envíos con un óptimo de ~4.000.
- En 2020 ningún mes duplica las bajas (la preocupación de KSZ, por la competencia 1 donde el mejor corte
  fue 11.500).

**Limitaciones.** 7 meses, uno muy atípico (202002, 213 BAJA+2). Usa el año de la prueba. No mide cómo
reacciona cada regla si las bajas se duplican: en ese caso el fijo sí fallaría.

**Propuesta, sin probar.** Fijo 3.900 más una **alarma**: si el N óptimo medido de m−2 sale de
[1.950; 7.800] (la mitad y el doble de 3.900) dos meses seguidos, el corte pasa al suavizado. En 2020 no se
habría disparado nunca (solo 202002 queda fuera, un mes). El diseño de la alarma está pendiente, con KSZ.

**¿Cambia el pipeline?** No, por ahora.

---

## 2. Reparar variables rotas en 202006–09 (03/12/2026) — carpeta `rotas_reparar/`

**Qué se probó.** Reemplazar las variables rotas **antes** de armar lags y deltas, sobre el 73 del ensayo
(10 semillas, mismos hiperparámetros). V0: vacío. R1: valor del mismo cliente en m−1 (sin m−1: vacío).
R2: R1 + indicador 0/1 por variable. R3: m−1, y sin m−1 la mediana de m−1. R4: R3 + indicador. Detector:
perfil (< 2 % de su nivel normal de los últimos 6 meses sanos, nivel ≥ 1.000 clientes), **calibrado solo con
2019** (`diagnostico.py`). Marcó 43 variables en 202006, 6 en 202002 y 6 en 202009.

**Regla fijada antes** (`rotas_reparar/plan.md`, commit 4a6a6b6). "Prometedora" si gana en 202006 (corte
fijo 3.900), la media de 06–09 es ≥ +1,6 M y el AUC medio no baja. Si empatan, se prefiere lo más simple.

**Control.** "Sin reparar" en 202006 reprodujo el ensayo exacto (diferencia máxima de probabilidad 0,0).

**Resultado** (`rotas_reparar/resultados.csv`; M contra el 73, corte fijo 3.900):

| | 202006 | 202007 | 202008 | 202009 | Media | Media meseta | ΔAUC medio |
|---|---|---|---|---|---|---|---|
| V0 vacío | −11,0 | −4,4 | −1,1 | 0,0 | −4,1 | −1,6 | +0,002 |
| **R1 mes anterior** | +7,7 | +7,7 | −3,3 | +2,2 | **+3,6** | +3,6 | +0,003 |
| R2 = R1 + indicador | +4,4 | +7,7 | −3,3 | +2,2 | +2,8 | +3,5 | +0,003 |
| R3 = m−1 + mediana | +8,8 | +5,5 | −4,4 | +1,1 | +2,8 | +3,6 | +0,004 |
| R4 = R3 + indicador | +8,8 | +4,4 | −2,2 | +2,2 | +3,3 | +3,2 | +0,004 |

- R1–R4 son prometedoras. En 202006 el AUC pasa de 0,920 a 0,930.
- Mes anterior contra vacío (R1 − V0): +7,7 M de media. Vacío pierde contra no hacer nada.
- Indicador (R2 − R1, R4 − R3) y mediana (R3 − R1): diferencias de −0,8 a +0,5 M, empates. Por la regla
  queda **R1** (lo más simple).
- 202008 negativo en todas (−2 a −4 M), dentro del ruido de un mes (~±3,3 M) y con el AUC algo mejor.
- **Por qué importa:** las 43 rotas de 202006 suman 26 % del gain y 29 % del SHAP del 69 (importancia de
  `analisis_dataset`, modelo de 2019), incluidas `mtarjeta_visa_consumo` (3.ª) y `mcuentas_saldo` (4.ª).
  Las 4 de cheques rechazados que el detector no marcó pesan 0,1 %; los descuentos de 202002 y 202009, 0,1 %.

**Limitaciones.** Un solo episodio de rotura, en pandemia; 202008–09 se miden fuera de secuencia; muchas
comparaciones contra un mismo margen. *Contaminación declarada:* una primera pasada del diagnóstico miró
2020 (`rotas_reparar/descartado_vio_2020/`); el único umbral tocado se revirtió. Cada mes tardó ~7 min
(no 5,3), sin las 4 de la sombra.

*Cambio posterior a la corrida (03/12, KSZ):* el encadenado de R1 pasa de 3 a 4 meses (`reparar.py`), por si
una rotura dura los 3 meses de la clase. `plan.md` queda como se fijó (decía 3). No cambia nada de lo
medido: ninguna variable estuvo rota dos meses seguidos (rotas en 202002, 202006 y 202009, sueltas), así que
el límite nunca se usó y no hace falta re-correr.

**¿Cambia el pipeline?** No todavía. Siguiente paso propuesto: R1 por la regla de 2019 (julio + agosto +
septiembre, margen 1,9 M) y por la rotura inducida en 201908; después, Ridge contra R1 y la sombra con R1.

---

## 3. Rotura inducida en 2019, 1 a 4 meses seguidos (03/12/2026) — `rotas_reparar/plan_rotura.md`

*(Usa datos de 2019; va acá porque continúa la entrada 2.)*

**Qué se probó.** `mtarjeta_visa_consumo` y `mcuentas_saldo` (~10 % del gain, elegidas por KSZ) en 0 durante
k = 1 a 4 meses seguidos terminando en 201909; roto, V0 y R1 contra un modelo limpio. 73, 5 semillas.
Solo se repara lo inducido. Regla fijada antes (commit 60d88d0): R1 sirve encadenado si en k = 4 recupera
≥ 50 % de lo perdido y no queda peor que V0; si la pérdida es < 2,4 M (margen de un mes), no se interpreta.

**Resultado** (`rotas_reparar/resultados_rotura.csv`; M):

| k | Pérdida (limpio − roto), corte 3.900 / meseta | V0 − roto | R1 − roto | AUC roto / V0 / R1 (limpio 0,9131) |
|---|---|---|---|---|
| 1 | −1,1 / +4,5 | +1,1 / +4,6 | −4,4 / +0,6 | 0,9078 / 0,9101 / 0,9116 |
| 2 | +1,1 / +1,6 | +3,3 / +0,4 | −6,6 / −7,3 | 0,9088 / 0,9101 / 0,9117 |
| 3 | −2,2 / +0,4 | 0,0 / −0,2 | 0,0 / −1,3 | 0,9139 / 0,9139 / 0,9133 |
| 4 | +2,2 / +1,4 | +2,2 / −0,3 | +3,3 / +1,4 | 0,9139 / 0,9140 / 0,9134 |

- **La rotura casi no hace perder plata**: salvo k = 1 en meseta, la pérdida queda debajo del margen de
  2,4 M. Por la regla, **el encadenado no se puede juzgar con esta prueba** (no es "R1 falla").
- **Mecanismo:** el modelo tiene sustitutos (`mcaja_ahorro`, los otros consumos y saldos de Visa). Con k ≥ 3
  la rotura entra al train y el modelo aprende a no usar esas dos: el AUC vuelve al del limpio.
- **En el AUC sí se ve algo** con k = 1 y 2 (rotura solo en el mes a predecir y en el lag): R1 recupera ~70 %
  de la caída y V0 ~40 %. Con k = 2, R1 pierde 6,6–7,3 M de ganancia contra roto, más que el margen; con un
  solo mes medido no se distingue de ruido, pero no es a favor.
- Comparado con 202006 (43 variables, 26 % del gain, 11 M de pérdida con vacío): ahí la rotura es lo bastante
  grande para medir; acá no.

**Datos intactos.** Hash de `historia/201909.parquet` y `202006.parquet` igual antes y después; toda la
historia sigue con fecha 01/12. Solo se escriben predicciones en `C:/Users/keila/datos/rotas_reparar/`.

**¿Cambia el pipeline?** No.

---

## Pendientes

- **Inflación (a)(b)(c) sobre el 73 + R1 en 202004–09** (pedido de KSZ, 04/12). Plan fijado en
  `inflacion/plan.md` (commit 9757c20) y script `inflacion/correr.py`. ~2 h 40 en la PC: esperando el
  "dale" de KSZ.
- Repetir la prueba de cortes en 2021 (clase conocida hasta 202106). Requiere predicciones nuevas:
  esperando OK de KSZ por el costo.
- **Alarma del corte: en pausa por pedido de KSZ (03/12), para más adelante.** Preguntas a responder:
  qué mide (N óptimo de m−2, cantidad de BAJA+2 o ganancia del fijo / mejor posible), umbrales (relativos
  a 3.900 o a la historia), cuántos meses seguidos (con la clase 2 meses atrasada), qué hace al dispararse
  y cuándo se apaga.
