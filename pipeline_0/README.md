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

Python ≥ 3.10 (probado con 3.14 en Windows 11). Desde la carpeta `pipeline_0/`:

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

## Machete: cómo correr el pipeline en la PC de KSZ

> **Desde el 10/12/2026 este es el `pipeline_0` (respaldo).** Se renombró de `py\pipeline` a `py\pipeline_0`, y su
> almacén de `datos\pipeline` a `datos\pipeline_0`. El nombre `pipeline` queda para el pipeline nuevo. Los comandos
> son los mismos; solo cambia la carpeta desde donde se corren.

### Cada vez que abro VS Code

1. Abrir una terminal (menú *Terminal → New Terminal*).
2. Ir a la carpeta del pipeline:
   ```
   cd C:\Users\keila\OneDrive\Desktop\py\pipeline_0
   ```
3. Correr el comando que haga falta, **siempre con `--config config/pc_ksz.json` antes de la palabra
   `run` o `dashboard`** (si va después, da error):
   ```
   ..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json run         # procesar los meses nuevos de input/
   ..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json dashboard   # abrir el tablero (http://localhost:8501)
   ```

**Nada se pierde** si apago la PC, cierro VS Code o me quedo sin internet: todo lo procesado está guardado en
`C:/Users/keila/datos/pipeline_0/store`, y el pipeline no necesita internet. Si la PC se apagó **en medio** de un
mes, se vuelve a correr el mismo comando (sin `--force`) y sigue desde donde quedó.

### Si el tablero aparece vacío (todos los meses con ✗ o ○)

Casi seguro se corrió algún comando **sin** `--config`. Sin esa opción, el pipeline usa `pipeline_0/store` (un
almacén vacío dentro de OneDrive) en vez del real, y el tablero muestra ese almacén vacío. Los datos no se
borraron (pasó el 09/12/2026). Para arreglarlo:

1. Cerrar el tablero viejo, que sigue prendido en el puerto 8501 mirando el almacén vacío. Sin este paso, el
   comando del tablero reabre el mismo tablero viejo:
   ```
   netstat -ano | findstr :8501          # el último número de la fila LISTENING es el proceso (PID)
   Stop-Process -Id <PID>
   ```
2. Abrirlo de nuevo con `--config`:
   ```
   ..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json dashboard
   ```

### Volver a procesar un mes que ya está procesado

```
..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json run input/202007.csv --force
```

`--force` borra lo calculado para ese mes (variables, predicciones, métricas) y **en el mismo paso lo vuelve a
procesar** con el archivo que esté en `input/`. Sirve para repetir un mes o reemplazarlo por un archivo corregido,
no para dejarlo sin procesar. **Solo se puede con el último mes cargado:** si ya hay un mes posterior, frena con
"La historia ya tiene meses posteriores" (no se reescribe el pasado).

### Si un mes falla: reemplazar el archivo y volver a correr

El pipeline marca un archivo como procesado recién en el último paso (`cerrar_mes`) y lo reconoce por su
**contenido** (huella SHA-256), no por el nombre. Un archivo que falló nunca queda como procesado, y uno corregido
cuenta como nuevo aunque se llame igual. Entonces **sí: si un mes falla y se reemplaza el archivo, se procesa.**
Lo único que cambia es si hace falta `--force`, según el paso en que falló (se ve en el tablero o en el log):

| Dónde falló | Qué pasó | Qué hacer |
|---|---|---|
| `leer_archivo` (nombre, separador, columnas, faltan meses anteriores) | No se escribió nada | Sacar el archivo de `input/`, poner el corregido y correr `run` **sin** `--force` |
| Después de `agregar_a_historia` (variables, entrenamiento, predicción) | El mes quedó en la historia con el archivo viejo; sin `--force` frena a propósito ("El mes ya está en la historia, cargado desde otro archivo") | Poner el corregido y correr `run input/<mes>.csv --force`: borra lo de ese mes y recalcula todo |
| La corrida se cortó a mitad (se apagó la PC) | El mismo archivo quedó a medio procesar | Volver a correr `run` **sin** `--force`: reutiliza lo cargado y sigue |

```
..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json run                              # todos los archivos nuevos de input/, en orden de mes
..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json run input/202007.csv             # un archivo puntual
..\.venv\Scripts\python.exe main.py --config config/pc_ksz.json run input/202007.csv --force     # reemplazar o repetir el último mes cargado
```

**Cuidados:**
- `run` sin nombre **frena en el primer archivo que falla** y no sigue con los siguientes. Arreglar el mes que
  falló antes de cargar el siguiente.
- Borrar de `input/` un archivo ya procesado bien es seguro: el pipeline trabaja con la copia en el almacén.
- En otra máquina (o en la VM) los comandos son los mismos con `python main.py ...`, y sin `--config` si se
  usan las carpetas por defecto.

## Configuración

**En la PC de KSZ** se usa `--config config/pc_ksz.json`: deja el almacén en
`C:/Users/keila/datos/pipeline_0/store`, fuera de OneDrive (ocupa varios GB y OneDrive lo sincronizaría).
`input/` y `output/` quedan dentro de esta carpeta (`py\pipeline_0`).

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
