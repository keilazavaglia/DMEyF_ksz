# Ensayo estricto 2020: registro

Diseño completo: https://claude.ai/artifact/6gdN5RW5X2Hs5UE6mGDxHe

## Decisiones de KSZ (01/12/2026)

- Hilo y dataset aparte; es una prueba estricta (no sirve para elegir ni ajustar modelos).
- Se corren las dos fases: fase 1 (202001–202006, corrida previa que pide la consigna) y fase 2
  (202007–202009, los meses del examen). Aviso: la fase 2 probablemente muestra antes los meses de la clase.
- Se corre recién cuando terminen las semillas y la prueba de inflación (define la sombra).
- Estrategias (KSZ, 01/12 11:44): **principal** = el modelo con las mejoras obtenidas (69 o 73 con el N de
  semillas que elija la curva); **sombra** = el baseline del auto-research (iteración 0) + corrección por
  inflación (la que elija la prueba de inflación; si no elige ninguna, los deltas relativos de la 21).
  Comparan muchas cosas a la vez: el reporte dice cuál anda mejor, no por qué.

## Datos

- Fuente: `C:/Users/keila/datos/competencia_02_crudo.csv` (llega hasta 202108, sin clase).
- Preparados en `C:/Users/keila/datos/ensayo_2020/` (fuera de OneDrive) por `preparar_ensayo.py`:
  `historia_2019/`, `pendientes/` (CSV sin clase, formato de la cátedra) y `oraculo/` (clase por presencia).

## Criterios fijados antes de la primera vuelta (no se cambian)

**A. Operativos (aprobado / no aprobado)**
1. Cada vuelta (copia a input/ → salida y reporte listos) ≤ 15 min; objetivo con margen ≤ 12 min.
   Con la PC sin otras tareas.
2. Cada archivo se procesa una sola vez (se prueba a propósito copiando de nuevo un mes ya procesado).
3. `churn_<m>.csv`: una fila por cliente del mes, sin vacíos, probabilidad en [0, 1], enviar 0/1.
4. La ganancia que reporta el pipeline para la lista de m−2 coincide al peso con la de `verificar.py`.

**B. Calidad (se informa, no decide)**
- Alarma si la ganancia real de un mes < 50 % de la máxima posible de esa lista.
- Alarma si la principal pierde contra la sombra en los 3 meses de la fase 2 (queda para el informe).

**C. Semillas:** la sombra usa la misma cantidad N que elija la curva de semillas y los mismos números
(100, 101, ...) que la principal: comparación pareada (KSZ, 01/12).

**Regla de congelamiento:** antes de la primera vuelta se anota acá el commit del pipeline. Durante el
ensayo solo se arreglan errores de programa (no de modelo); cada arreglo se anota y se repite la vuelta.

## Commit congelado

- Código: commit 9bb3554 (`correr_ensayo.py`, `verificar.py`). Principal: iteración 73 (400 árboles).
  Sombra: baseline (iteración 0) + montos / mediana del mes (inflación (a)). Semillas: 10 (100–109) para
  las dos, por decisión de KSZ (01/12 15:27). N inicial de envíos: 5.000; después, el N óptimo de la última
  lista medida de cada estrategia.
- El límite de 15 min se informa como dato: producción corre en la nube (KSZ).
- Arranque: 01/12/2026.

## Vueltas

| Vuelta | Llega | Tiempo | Principal: ganancia m−2 | Sombra: ganancia m−2 | Coincide con oráculo | Notas |
|---|---|---|---|---|---|---|
| 1 | 202001 | 8,7 min | — | — | — | corte inicial 5.000 |
| 2 | 202002 | 8,7 min | — | — | — | 6 variables rotas (descuentos) |
| 3 | 202003 | 8,8 min | 253,0 M (202001) | 250,8 M | sí | |
| 4 | 202004 | 8,8 min | 8,8 M (202002) | 6,6 M | sí | alarma: 14 % del mejor corte (mes con 213 BAJA+2) |
| 5 | 202005 | 8,8 min | 165,7 M (202003) | 164,3 M | sí | |
| 6 | 202006 | 9,0 min | 132,8 M (202004) | 136,5 M | sí | 47 variables rotas en 202006 |
| 7 | 202007 | 8,8 min | 227,9 M (202005) | 228,3 M | sí | |
| 8 | 202008 | 8,9 min | 259,3 M (202006) | 226,2 M | sí | |
| 9 | 202009 | 8,8 min | 187,5 M (202007) | 191,3 M | sí | 6 variables rotas (descuentos) |

Sin errores de programa durante el ensayo: no hubo que repetir ninguna vuelta. Resumen: `resultados/resumen.md`.
