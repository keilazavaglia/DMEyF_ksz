# Cambios al pipeline que salen de la prueba de caos (para aplicar juntos, con OK de KSZ)

Nada de esto está aplicado todavía. Se completa con la tabla de resultados (`RESULTADOS.md`).

## Decididos por KSZ

1. **Volver a frenar si falta la referencia de calidad** (`store/referencia/calidad.json`). Decisión de KSZ, 08/12/2026:
   "ese freno deberíamos agregarlo de nuevo [...] debería saltarme que calidad no está si no cargué 2019".
   - Hoy (cambio nuestro del 06/12) solo da alerta grave y sigue. Sin ese archivo **no se detectan ni se reparan
     las variables rotas** (`is_broken` exige `varies_share >= 0.5` y la referencia queda vacía) ni se calcula el PSI.
   - Cambio: en `quality/checks.py` (`check_content`), volver al `StopRun` de Jaqui con un mensaje claro:
     "Falta la referencia de calidad (store/referencia/calidad.json): correr `main.py setup` (carga 2019)".
   - Casos de la prueba que lo muestran: 66 (julio sano sin referencia) y 66b (sin referencia + ctrx_quarter vacía).

## Propuestos (08/12, a partir de `RESULTADOS.md`; esperan decisión de KSZ)

Ordenados por prioridad. Ninguno cambia el modelo ni las variables: solo la lectura del archivo y las alertas.

### A. Que el mes no se frene por formato (requisito de KSZ; casos 1, 5, 9, 10, 18, 61)

2. **Lectura tolerante** en `ingestion/monthly.py` (`read_file`):
   - Separador: si con coma sale una sola columna, probar `;` y tabulación antes de frenar (alerta aviso). (Caso 1)
   - Encabezados: comparar sin mayúsculas ni espacios (`NUMERO_DE_CLIENTE`, `" mcaja_ahorro"`). (Variante de 5)
   - Filas mal formadas o archivo cortado: leer con `ignore_errors` / `store_rejects` de DuckDB. Las filas rechazadas
     van a `store/cuarentena/` con alerta **grave** y el resto del mes sigue. (Casos 9 y 10: hoy una sola fila
     tira el mes entero con un error que no es un freno pensado)
   - Sin encabezado (caso 5): si la primera fila son números y hay 154 columnas, usar los nombres del esquema 2019
     en orden, con alerta grave. Discutible: si el orden de las columnas cambió, entra mal. Alternativa: frenar.
3. **foto_mes en otro formato** (caso 61): aceptar `2020-07`, `2020/07`, `07/2020` y convertir a 202007, con aviso.
   Cuidado con `202007.5`, que hoy se redondea a 202008: tratar los decimales que no son `.0` como inválidos.
4. **Archivos que no se reconocen** (caso 18): `run` sin argumento avisa si en `input/` hay archivos que no son
   `<yyyymm>.csv` (por ejemplo `.csv.gz`, `.txt`, `julio.csv`), en vez de decir "no hay archivos nuevos".
   Opcional: leer también `<yyyymm>.csv.gz`.
5. **Salida de emergencia** (red de seguridad para cualquier freno o error antes de predecir): escribir
   `churn_<m>.csv` con la lista del mes anterior (S1 de M−1, clientes y orden de junio), marcada como emergencia,
   con alerta grave. Así siempre hay una lista. Discutible: ¿es mejor entregar la lista de junio que no entregar?
   Los casos 20 y 59 (llega junio de nuevo) se quedan frenados igual: ahí la salida de emergencia es lo único posible.

### B. Que lo silencioso avise (casos 11, 32, 33, 44, 46, 57, 63, 64)

Solo alertas (no frenan ni reparan), en `quality/checks.py`:

6. **Cantidad de clientes** contra el mes anterior: si cambia más de ±10 %, grave. (11: −50 %; 63: −5 %; 64: ×10)
   Medido en el almacén (201902–202007): de un mes a otro crece entre +0,3 % y +2,4 %, nunca baja.
7. **Clientes que estaban el mes anterior**: medido 201902–202007, entre 97,0 % y 99,5 %; si es menos de 95 %, grave. (57: 0 %; 51: ≈ 90 %; 64: 10 %)
8. **Escala de los montos**: mediana del mes ÷ mediana del mes anterior, por variable, fuera de [0,5; 2] → grave.
   (44: ÷1.000; 32: corridas) La inflación mensual de 2020 (~2–4 %) queda lejos del umbral.
9. **Estabilidad por cliente**: para las 20 variables top, correlación entre el valor de cada cliente en M y en M−1.
   Si cae mucho contra la historia → grave. Detecta columnas intercambiadas, corridas y recodificadas (33, 32, 46),
   que hoy pasan sin ninguna alerta. Es el chequeo más nuevo de la lista: hay que calibrarlo con 2019.
10. **Gravedad**: valores no numéricos y faltantes inesperados pasan a **grave** si son de las 20 variables top
    (34, 41, 49). Y la coma decimal (`1234,56`) se convierte en vez de quedar vacía (34).
11. **No contaminar la medición de M−2**: si los chequeos 6 o 7 saltan, la ganancia de M−2 se registra marcada como
    "no confiable" (en el caso 11 mayo pasó de 241 M a 2.609 M). Y avisar que S1 va a reentrenar con esas clases.

### C. Menores

12. **Corridas interrumpidas** (caso 23): al empezar, marcar como `interrumpida` las corridas que quedaron `en_curso`
    (hoy quedan "en curso" para siempre en el tablero).
13. **`Inf`** (caso 43): tratarlo como vacío con aviso. Hoy es inocuo, pero puede romper los cocientes de los deltas.

### Qué NO se propone

- Reparar automáticamente columnas intercambiadas o corridas: no se puede saber con seguridad cuál es cuál. Solo avisar.
- Frenar por los chequeos nuevos: contradice el requisito de KSZ. Son alertas para mirar el tablero en los 15 minutos.
