# Pipeline productivo de bajas (competencia 2)

Cada mes recibe `input/<yyyymm>.csv`, lo controla, lo guarda en la historia, arma las variables y escribe
`output/churn_<yyyymm>.csv` (`numero_de_cliente`, `probabilidad`, `enviar`, `posicion`, `estrategia`) con la
recomendación de la estrategia principal. Corren tres estrategias y se comparan en el tablero.

- **Diseño y decisiones:** [`DISENO_PIPELINE.md`](DISENO_PIPELINE.md) (documento vivo).
- **Base:** la arquitectura es la del pipeline de Jaqui (`pipeline_c2`, repo `JaquelineGirabel/dmeyf2026_original`,
  rama `feature/pipeline`), copiada sin cambios en el commit `b4b6878` y adaptada. Su README original está en
  [`README_JAQUI.md`](README_JAQUI.md) (lo que dice de S1/S2/S3, Optuna y percentiles ya no aplica).

## Las tres estrategias

| | Receta | Se reentrena | Rol |
|---|---|---|---|
| **S1 principal** | modelo 4m + R1: 602 variables (lags y deltas relativos de montos), peso 2 a BAJA+2, 275 árboles | cada mes, últimos 4 meses con clase | escribe la salida |
| **S2 congelada** | la de S1 | nunca: entrenada una vez con 201906–201909 | respaldo de S1 y control "¿sirve reentrenar?" |
| **S3 sombra** | baseline + R1 + montos ÷ mediana del mes: 760 variables, 505 árboles | cada mes, últimos 4 meses | comparación |

Todas: positivas BAJA+1 y BAJA+2, undersampling 10 % por árbol, 10 semillas (100–109), y contactan a los
**4.100** clientes con mayor probabilidad. Variables rotas: regla de Jaqui (un solo valor para todos los clientes,
cuando en 2019 variaba) y cada cliente recibe su valor del mes anterior. Un id malo nunca frena el mes.

## Instalación

Python ≥ 3.10 (probado con 3.14 en Windows 11). Desde la carpeta `pipeline/`:

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt      # en Linux: .venv/bin/python
```

En la PC de KSZ se usa el entorno de la carpeta de arriba: `..\.venv\Scripts\python.exe`.

## Uso

```
# 0. Una sola vez: el esquema congelado de 2019 (ya está en git: config/esquema_2019.json)
python tools/esquema_2019.py --fuente <competencia_02_crudo.csv>

# 1. Archivos mensuales de 2020 para probar (por defecto en tools/entradas_simuladas/, fuera de git; --salida cambia la carpeta)
python tools/make_inputs.py --fuente <competencia_02_crudo.csv>

# 2. Una sola vez: cargar 201901–201912 del archivo crudo (como en el pipeline de Jaqui): historia, clases
#    (201911 sin BAJA+2 y 201912 sin clase hasta que entre 2020), perfil, variables rotas y variables de cada mes
python main.py setup --historia <competencia_02_crudo.csv>

# 3. Una sola vez: modelo congelado de S2 (201906–201909) y backtest 201911–201912
python main.py train

# 5. Cada mes de 2020: copiar el archivo a input/ y procesarlo
copy tools\entradas_simuladas\202001.csv input\
python main.py run

# Tablero (Streamlit, http://localhost:8501) y pasos de cada flujo
python main.py dashboard
python main.py dag
```

- `run` sin argumentos procesa, en orden de mes, todos los archivos de `input/` que no se procesaron todavía.
  `--force` reprocesa uno ya procesado; `--sin-dashboard` no abre el navegador.
- En una VM sin pantalla el tablero no se abre solo: se ve con un túnel `ssh -L 8501:localhost:8501 usuario@vm`.
- **Prueba rápida** del circuito (2 semillas, 20 árboles; los resultados no sirven para decidir), en carpetas aparte:
  `PIPELINE_QUICK_TEST=1 PIPELINE_STORE_DIR=store_prueba PIPELINE_INPUT_DIR=input_prueba PIPELINE_OUTPUT_DIR=output_prueba`.

## Comandos de operación: qué hacer si un mes falla

El pipeline marca un archivo como procesado recién en el último paso (`cerrar_mes`) y lo reconoce por su
**contenido** (huella SHA-256), no por el nombre. Un archivo que falló nunca queda como procesado; uno corregido
cuenta como nuevo aunque se llame igual. Qué hacer depende del paso en que falló (dashboard o log):

| Dónde falló | Qué pasó | Qué hacer |
|---|---|---|
| `leer_archivo` (nombre, separador, columnas, faltan meses anteriores) | No se escribió nada | Sacar el archivo de `input/`, poner el corregido y correr `python main.py run` |
| Después de `agregar_a_historia` (variables, entrenamiento, predicción) | El mes quedó en la historia (`store/historia/crudo/<mes>.parquet`) con el archivo viejo; sin `--force` frena a propósito ("El mes ya está en la historia, cargado desde otro archivo") | Poner el corregido y correr `python main.py run input/<mes>.csv --force`: borra variables, predicciones y métricas de ese mes y recalcula todo |
| La corrida se cortó a mitad (se apagó la PC) | El mismo archivo quedó a medio procesar | Volver a correr el mismo archivo: `python main.py run` (sin `--force`); reutiliza lo cargado y sigue |

```
python main.py run                              # todos los archivos nuevos de input/, en orden de mes
python main.py run input/202007.csv             # un archivo puntual
python main.py run input/202007.csv --force     # reemplazar un mes ya cargado con un archivo corregido
```

**Dos cuidados:**
- `run` sin nombre **frena en el primer archivo que falla** y no sigue con los siguientes.
- **No se reescribe el pasado:** si ya se procesó un mes posterior, no se puede reemplazar uno anterior (frena con
  "La historia ya tiene meses posteriores"). Arreglar el mes que falló antes de cargar el siguiente.
- Borrar de `input/` un archivo ya procesado bien es seguro: el pipeline trabaja con la copia en `store/`.

## Configuración

**En la PC de KSZ** se usa `--config config/pc_ksz.json`: deja el almacén, `input/` y `output/` en
`C:/Users/keila/datos/pipeline/`, fuera de OneDrive (el almacén ocupa varios GB y OneDrive lo sincronizaría).

Todo en `config/settings.py`; se pisa con `--config archivo.json` o con variables de entorno `PIPELINE_<CAMPO>`
(por ejemplo `PIPELINE_THREADS=8`, `PIPELINE_N_SEND=3900`). Las rutas son relativas a esta carpeta.

## Estructura

```
main.py, orchestrator.py   el comando y el orden de los pasos (qué pasa si uno falla)
config/                    configuración y esquema congelado de 2019
ingestion/                 leer y controlar el CSV, ids, historia, clases
quality/                   columnas, tipos, perfil, variables rotas, vacíos, PSI
features/                  R1 y recetas de variables (r4m, sombra), guardadas por mes
strategies/                S1, S2, S3 (recipe.py + params.json) y cómo se corre una estrategia
modeling/                  LightGBM: entrenar una semilla, guardar y leer modelos
evaluation/                ganancia, AUC, curvas y medición de M−2; cierre del mes
storage/                   archivos por mes y base SQLite (corridas, alertas, métricas)
dashboard/                 tablero Streamlit
tests/                     control de que las variables coinciden con el auto-research
tools/                     esquema 2019 y archivos de prueba
```
