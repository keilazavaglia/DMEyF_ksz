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

## Pendientes

- Repetir la prueba de cortes en 2021 (clase conocida hasta 202106). Requiere predicciones nuevas:
  esperando OK de KSZ por el costo.
- **Alarma del corte: en pausa por pedido de KSZ (03/12), para más adelante.** Preguntas a responder:
  qué mide (N óptimo de m−2, cantidad de BAJA+2 o ganancia del fijo / mejor posible), umbrales (relativos
  a 3.900 o a la historia), cuántos meses seguidos (con la clase 2 meses atrasada), qué hace al dispararse
  y cuándo se apaga.
