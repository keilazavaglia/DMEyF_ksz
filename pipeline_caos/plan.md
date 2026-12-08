# Prueba de caos: julio 2020 "algo mal" (plan fijado ANTES de correr)

Fecha: 08/12/2026. Pedido de KSZ (07/12): meter un julio defectuoso y ver cómo lo toma el pipeline.
KSZ eligió los 27 casos marcados con ★ de la lista de 65 (hilo "Probar el pipeline con julio defectuoso").

## Pregunta

Para cada falla del archivo de julio: ¿el pipeline la **detecta** (alerta que nombra el problema, y con qué
gravedad)? ¿**Se frena** (sin `churn_202007.csv`) o sigue? ¿La **lista** de 4.100 sale igual que con el julio sano?
Requisito de KSZ que se pone a prueba: el mes nunca se frena.

## Cómo (todo aislado; el pipeline y su almacén real no se tocan)

- **Datos:** el 202007 real sin clase (`tools/make_inputs.py --meses 202007 --permitir-meses-de-clase`), en
  `C:/Users/keila/datos/pipeline/entradas/202007.csv`. Cada caso es una copia de ese archivo con UNA falla.
- **Almacén:** copia del almacén real en `C:/Users/keila/datos/pipeline/caos/base`, a la que se le saca julio
  (lo procesó KSZ el 07/12): crudo, variables, scores, alertas, perfiles, predicciones y la corrida 9. Cada caso
  corre en `caos/trabajo`, que se restaura a `base` antes de cada caso (se borra lo nuevo y se recopia lo cambiado).
  Variables de entorno `PIPELINE_STORE_DIR/INPUT_DIR/OUTPUT_DIR`; `--sin-dashboard`.
- **Modo completo** (no el rápido que proponía): los modelos de S1 y S3 para julio (entrenados con 202002–05)
  ya están guardados, así que cada caso solo lee, controla, arma variables y predice. Ventaja: la lista que se
  compara es la del modelo real.
- **Casos que cambian la población de julio** (11, 51, 57, 63): cambian las clases de mayo (un cliente que "falta"
  en julio pasa a BAJA+2 en mayo) y en la realidad S1 reentrenaría con esas clases. En esos casos se borra el modelo
  r4m de 202002–05 de la copia para que S1 reentrene (≈ 5 min más). S3 no se reentrena (sombra).
- **Controles:** C0a julio sano con modelos guardados; C0b julio sano con S1 reentrenando. Los dos tienen que dar
  la misma lista que `pipeline/output/churn_202007.csv` (LightGBM determinístico). Eso mide el ruido.
- Lo corre Claude (repetitivo). Script: `pipeline_caos/caos.py`; resultados en `pipeline_caos/resultados.jsonl`
  y `pipeline_caos/RESULTADOS.md`.

## Criterios (fijados antes)

1. **Resultado:** estado de la corrida (ok, detenida, error o sin corrida) y si existe un `churn_202007.csv`
   válido (4.100 con enviar = 1, ids enteros y sin repetir).
2. **Detección:** alertas de la corrida que nombran el problema y su gravedad.
3. **Lista:** % de los 4.100 en común con el control. "Igual" ≥ 99 % si los controles dan 100 %; si no, el ruido
   medido menos 1 punto.
4. **Veredicto:** *Bien* = detecta y sigue (o la falla es inocua y la lista es igual); *Silencioso* = la lista
   cambia más que el ruido sin una alerta grave; *Frena* = no hay salida (choca con el requisito).
   Además se anota la ganancia de mayo medida en la corrida (si la falla contamina la medición de M−2).

## Casos y lo que se espera leyendo el código (predicción escrita antes)

| # | Falla | Predicción |
|---|---|---|
| 1 | Separador `;` | Frena ("una sola columna") |
| 3 | BOM de Excel al inicio | ? (lo maneja, o no encuentra numero_de_cliente y frena) |
| 5 | Sin encabezado | Frena (falta la clave) |
| 9 | Una fila con un campo de más, en el medio | ? (¿error de lectura que frena todo?) |
| 10 | Cortado a la mitad de una fila | ? |
| 11 | Cortado limpio: la mitad de los clientes | Silencioso (no hay chequeo de cantidad de clientes) |
| 18 | Llega `202007.csv.gz` | No pasa nada: "no hay archivos nuevos", sin salida ni alerta |
| 20 | Junio reenviado con nombre de julio | Frena ("ya se procesó") |
| 23 | Se corta la corrida a la mitad y se relanza | Sigue desde donde quedó |
| 24 | Falta `ctrx_quarter` | Sigue, la crea vacía, grave; ¿rota y reparada? |
| 28 | Viene `clase_ternaria` (sintética) | Se ignora con aviso; lista igual |
| 32 | Datos corridos una columna a la derecha (desde la 3.ª) | Silencioso, lista muy distinta |
| 33 | `mcaja_ahorro` ↔ `mcuenta_corriente` intercambiadas | Silencioso |
| 34 | `mcaja_ahorro` con coma decimal (`"1234,56"`) | Aviso leve; lista cambia |
| 37 | Enteros escritos `12.0` | Bien (todas las variables son DOUBLE en el esquema) |
| 41 | `#N/A`, `-`, `#¡VALOR!` en el 5 % de 2 variables top | Aviso leve (vacíos) |
| 43 | `Inf` / `-Inf` en el 1 % de `mcaja_ahorro` | ? (puede romper los cocientes) |
| 44 | Montos ÷ 1.000 | Silencioso |
| 46 | `Visa_status` recodificada (+1) | Silencioso |
| 48 | `ctrx_quarter` 100 % vacía (columna presente) | ? (¿rota? ¿reparada?) |
| 49 | 30 % de vacíos al azar en las 20 más importantes | Aviso de faltantes; lista cambia |
| 51 | 10 % de ids en notación científica con 6 cifras | Aviso leve; ids equivocados en la lista |
| 53 | 500 filas repetidas | Grave, queda la primera; lista igual |
| 57 | Todos los ids renumerados | Silencioso; lista muy distinta |
| 59 | foto_mes 202006 en 202007.csv | Frena |
| 63 | foto_mes vacío en el 5 % de las filas | Aviso (descarta); esos clientes sin predicción |
| 64 | 10 veces más filas (julio + 9 copias con ids nuevos) | ¿Entra en 15 min? |

## Limitaciones

Una falla por caso (en la realidad pueden venir combinadas). La gravedad depende de la columna elegida (se eligieron
de las más importantes: peor caso). En los casos sin reentrenar, S1 usa el modelo de julio sano. El caso 23 corta
el proceso de golpe (como un corte de luz), no con Ctrl+C. La clase del caso 28 es sintética (no hay clase real
de julio en el crudo).
