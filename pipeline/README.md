# Pipeline de churn — Competencia 2 (KSZ)

Pipeline productivo que procesa, mes a mes, el archivo de clientes del banco y genera:

1. **La lista para marketing**: `output/churn_<yyyymm>.csv`, con `numero_de_cliente`, `probabilidad` y `enviar`
   (1 = se contacta al cliente con la campaña de retención, 0 = no), más `posicion` (orden por score) y `estrategia`.
2. **El reporte de seguimiento** (dashboard): acumulativo, muestra todos los meses procesados y se actualiza solo
   mientras corre cada mes.

Cada mes la lista tiene que estar lista en **15 minutos como máximo**, desde que se copia el archivo en `input/`.

**De dónde sale.** La estructura (chequeos de calidad, orquestador, dashboard, deshacer, alertas, respaldo por tiempo)
es la del pipeline de Jaqui (`py/pipeline_1`). Las variables, los modelos y las estrategias son los nuestros, elegidos
en el auto-research con datos de 2019 (`py/pipeline_0`, `MODELO_VIGENTE.md`). Armado el 10/12/2026.

Corren **tres estrategias**:

| Estrategia | Qué es | Cuándo genera la salida |
|---|---|---|
| **S1 · Principal** | modelo 4m: variables r4m (602), peso 2 a BAJA+2, hiperparámetros del Optuna de 4 meses; se reentrena cada mes con los 4 meses M−5 a M−2; 10 semillas fijas (100–109) | es la **principal**: genera la lista |
| **S2 · Congelada** | la misma receta de la S1, entrenada **una sola vez** con 201906–201909 y nunca reentrenada | si la S1 falla o no llega a entrenar a tiempo (respaldo); además mide cuánto aporta reentrenar |
| **S3 · Sombra** | variables del baseline con cada monto dividido por la mediana del mes (sin efecto de la inflación), 760 variables, hiperparámetros propios de 4 meses; se reentrena cada mes; hasta 8 semillas con freno de reloj | se compara en el reporte; pasa a principal si le gana a la S1 por más de 5 M por mes durante 3 meses medidos |

Las tres contactan al **3,1 % de la cartera** con mayor score. Las **variables rotas** (un solo valor para todos los
clientes en el mes) toman el valor del mes anterior, en las tres.

En el código, cada estrategia es una carpeta de `strategies/`: `s1_principal`, `s2_congelada` y `s3_sombra`.

---

## Índice

1. [Machete: los comandos en la PC de KSZ](#machete-los-comandos-en-la-pc-de-ksz)
2. [Instalación](#instalación)
3. [Uso (detalle)](#uso-detalle)
4. [Estructura](#estructura)
5. [Las estrategias](#las-estrategias)
6. [Qué mes se usa para qué](#qué-mes-se-usa-para-qué)
7. [Qué estrategia genera la salida cada mes](#qué-estrategia-genera-la-salida-cada-mes)
8. [Flujos (DAG) y qué decide cada chequeo](#flujos-dag-y-qué-decide-cada-chequeo)
9. [Semillas y tiempo](#semillas-y-tiempo)
10. [Almacenamiento](#almacenamiento)
11. [Dashboard](#dashboard)
12. [Tiempos medidos](#tiempos-medidos)
13. [Cómo agregar una estrategia](#cómo-agregar-una-estrategia)

---

## Machete: los comandos en la PC de KSZ

Todo se corre en **PowerShell**, parado en la carpeta del pipeline, con el Python del entorno de `py` y **siempre con
`--config config\pc_ksz.json`** (ahí están las rutas de esta PC: el almacén en `C:\Users\keila\datos\pipeline\store`,
afuera de OneDrive, y el crudo de 2019). Sin `--config`, el pipeline usaría otro almacén.

```powershell
cd C:\Users\keila\OneDrive\Desktop\py\pipeline
```

**Una sola vez** (ya hecho el 10/12/2026; no hace falta repetirlo):

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json setup
```

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json train
```

- `setup`: carga la historia 201901–201912 desde `C:\Users\keila\datos\competencia_02_crudo.csv` (≈ 1 min).
- `train`: arma las variables de 2019 (r4m y sombra), entrena la S2 congelada (201906–201909) y hace el backtest de
  201911 y 201912 (≈ 30 min). Si se corta, relanzarlo sigue desde donde quedó.

**Cada mes** (por ejemplo, 202007 en la clase):

1. Copiar el archivo del mes a `input\` (el nombre tiene que decir el mes: `202007.csv`).
2. Procesarlo (abre el dashboard en el navegador):

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json run
```

3. La lista queda en `output\churn_202007.csv`; el reporte, en el dashboard.

**Abrir el dashboard sin procesar nada:**

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json dashboard
```

**Si algo salió mal:**

- Procesar de nuevo un mes que ya se procesó (o reemplazarlo por otra versión del archivo), si no hay meses
  posteriores:

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json run input\202007.csv --force
```

- Volver atrás: sacar de la historia un mes y todos los posteriores (sin `--confirmar` solo muestra qué borraría):

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json deshacer 202007
```

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json deshacer 202007 --confirmar
```

- Procesar sin abrir el navegador: agregar `--sin-dashboard` al final de `run` o `train`.
- Ver los pasos de cada flujo:

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json dag
```

**Qué mirar si un mes falla:** el mensaje en la consola, la pestaña Ejecución del dashboard (qué paso falló y por
qué) y el registro `C:\Users\keila\datos\pipeline\store\logs\pipeline.log`. Si el mes no se procesó por un problema
del archivo (nombre, separador, faltan meses anteriores), se corrige el archivo y se vuelve a correr `run`.

**No correr nada pesado en la PC mientras procesa un mes**: el reloj de 15 minutos es real y otra tarea lo alarga.

---

## Instalación

En la PC de KSZ ya está todo instalado en `py\.venv` (Python 3.12, LightGBM, pandas, DuckDB, Streamlit). No
instalar ni actualizar nada sin decidirlo antes.

En otra máquina (Linux o macOS), con Python ≥ 3.10:

```bash
bash tools/setup.sh
```

Crea un entorno `.venv/` dentro de la carpeta (o instala con `pip install --user` si la máquina no deja crear
entornos). Hilos y memoria se ajustan en `config/settings.py`, con un JSON (`--config archivo.json`) o con variables
de entorno: `PIPELINE_THREADS=4`, `PIPELINE_DUCKDB_MEMORY_LIMIT=4GB`. En la PC de KSZ: todos los hilos y 6 GB para
DuckDB.

## Uso (detalle)

- `run` sin argumentos procesa, en orden de mes, todos los archivos de `input/` que todavía no se procesaron; los que
  no tienen un mes reconocible en el nombre se ignoran con un aviso. El nombre sigue la misma regla que `foto_mes`:
  `202007.csv` y también `2020-07.csv`, `07-2020.csv`, `072020.csv`, `2020_07.csv`, etc. (ver la tabla de chequeos).
  `run input\202003.csv` procesa uno solo. `--force` reprocesa un archivo ya procesado o reemplaza un mes cargado
  desde otro archivo. `--sin-dashboard` no abre el navegador.
- **Otra versión de un mes ya procesado.** Si se cambia `input\202007.csv` por otro archivo, el dashboard marca el
  mes con ↻ y ofrece **Reemplazar** (equivale a `run input\202007.csv --force`). Se descartan las variables,
  predicciones y salida del mes calculadas con la versión anterior, la medición real de M−2 y los modelos entrenados
  con M−2 o posteriores. Solo se puede si la historia no tiene meses posteriores.
- **Volver a empezar desde un mes** (por ejemplo, reprocesar 202007 con 202008 ya procesado). Sacar los archivos de
  `input/` no alcanza: los meses siguen en la historia. `deshacer 202007 --confirmar` deja el pipeline como si 202007
  y los posteriores nunca se hubieran procesado: borra de la historia esos meses, sus variables, predicciones,
  mediciones desde 202005, modelos entrenados con esos meses, `output/churn_<mes>.csv` y el registro de sus corridas.
  `--borrar-input` borra también sus archivos de `input/`. No toca 2019 ni el train, y no corre si hay otra corrida en
  curso. Desde el dashboard: pestaña Ejecución, desplegable **Volver atrás**.

**Archivos de prueba** (202001–202006, a partir del crudo):

```bash
python tools/make_inputs.py                                           # meses de prueba
python tools/make_inputs.py --romper mcomisiones --mes 202004        # variable rota
```

Quedan en `tools/entradas_simuladas/` (no en `input/`: copiarlos es lo que dispara el proceso).

---

## Estructura

En la raíz hay solo dos archivos de código: `main.py` (el comando) y `orchestrator.py` (el orden de los pasos).
Cada componente vive en su carpeta, y cada paso del orquestador dice en qué carpeta está su código
(`main.py dag` lo muestra).

```
pipeline/
├── main.py           el único comando: setup | train | run | deshacer | dashboard | dag
├── orchestrator.py   el DAG: orden de los pasos, qué hacer si falla un chequeo, seguir después de un corte
├── README.md
├── requirements.txt
│
├── config/           settings.py (estrategias, principal, respaldo, corte 3,1 %, semillas, reloj),
│                     pc_ksz.json (rutas de la PC de KSZ), esquema_2019.json (columnas y los 73 montos)
├── ingestion/        leer input/<yyyymm>.csv, chequear el archivo, agregarlo a la historia, clases
├── quality/          columnas, faltantes, variables rotas, PSI → alertas
├── features/         build.py: reparación de rotas (valor del mes anterior) y las dos recetas (r4m y sombra),
│                     copia de las funciones del auto-research; steps.py: los pasos de variables
├── modeling/         LightGBM (undersampling por árbol, peso de BAJA+2, semillas fijas, caché de modelos)
├── strategies/
│   ├── core.py       lo común a toda estrategia (semillas, caché de modelos, freno de reloj)
│   ├── runner.py     correr una estrategia sobre un mes, elegir la principal, escribir la salida, backtest
│   ├── selection.py  la regla que decide la principal del mes (5 M por mes durante 3 meses)
│   ├── s1_principal/ recipe.py + params.json (hiperparámetros del Optuna de 4 meses, peso 2)
│   ├── s2_congelada/ recipe.py (usa el params.json de la S1)
│   └── s3_sombra/    recipe.py + params.json (hiperparámetros propios de la sombra)
├── evaluation/       curva de ganancia, AUC, métricas reales del mes M−2, cierre del mes
├── storage/          dónde vive todo lo calculado (parquet por mes + SQLite)
├── dashboard/        app de Streamlit (solo lee el almacén) + launcher que lo abre
├── tools/            make_inputs.py, setup.sh
└── input/  output/   archivos del mes y listas entregadas
```

El almacén (`store/`) está fuera de la carpeta, en `C:\Users\keila\datos\pipeline\store` (lo fija `pc_ksz.json`).

---

## Las estrategias

Todo se eligió **antes** del pipeline, en el auto-research, solo con datos de 2019. El pipeline recibe las recetas y
los hiperparámetros fijos (`strategies/<estrategia>/params.json`) y no busca nada: no hay Optuna dentro del pipeline.

Lo común a las tres:

- LightGBM `binary`. Positivas: BAJA+1 y BAJA+2 (etiqueta 1); CONTINUA, etiqueta 0.
- Undersampling por árbol r = 0,1: cada árbol ve el `bagging_fraction` de las positivas y el `bagging_fraction × 0,1`
  de las CONTINUA, sorteadas de nuevo en cada árbol.
- Predicción = promedio de las semillas. Se contacta al 3,1 % de los clientes con mayor score.
- Variables rotas → valor del mes anterior (regla R1: rota = un solo valor para todos los clientes en el mes).

### S1 · Principal (modelo 4m)

| | |
|---|---|
| Variables (r4m, 602) | las 152 originales, lags 1 y 2 de todas, deltas 1 y 2 **relativos** de los 73 montos |
| Peso | BAJA+2 cuenta doble al entrenar (peso 2); BAJA+1 y CONTINUA, 1 |
| Hiperparámetros | 163 hojas, learning rate 0,0227, mínimo 183 por hoja, feature fraction 0,487, bagging fraction 0,907, 275 árboles |
| De dónde salen | Optuna por ganancia, entrena 201901–201904, valida 201906 (intento 43); juzgado en jul, ago y sep 2019 contra el modelo anterior (73) |
| Entrenamiento | cada mes, con los 4 meses M−5 a M−2 |
| Semillas | 10 fijas (100–109), mientras entren en el tiempo |
| Corte | 3,1 % de la cartera: máximo de las curvas de ganancia jul–sep 2019 del 4m (plano entre 3,0 y 3,2 %) |

### S2 · Congelada

La misma receta, hiperparámetros, peso y corte de la S1, entrenada **una sola vez** (en `train`) con 201906–201909,
10 semillas. En producción solo predice (≈ 20 s). Dos usos:

- **Respaldo:** si la S1 falla o no llega a entrenar ninguna semilla, la lista sale de la S2.
- **Control:** su ganancia real, mes a mes, muestra cuánto aporta reentrenar la S1 cada mes.

### S3 · Sombra

| | |
|---|---|
| Variables (sombra, 760) | las del baseline del auto-research, con cada monto dividido por la mediana de su variable en el mes (así los montos no crecen con la inflación); lags y deltas absolutos de todas |
| Peso | 1 para todas las clases |
| Hiperparámetros | 115 hojas, learning rate 0,0146, mínimo 85 por hoja, feature fraction 0,434, bagging fraction 0,715, 342 árboles |
| De dónde salen | Optuna propio con 4 meses (entrena 201901–201904, valida 201906, intento 27); juzgado en jul–sep 2019 contra la sombra con los hiperparámetros del baseline: +6,4 M por mes |
| Entrenamiento | cada mes, con los 4 meses M−5 a M−2 |
| Semillas | hasta 8 (100–107), después de la salida, sin empezar una que termine después de 14,5 min desde el inicio del mes; si no entran todas, predice con las que tiene y avisa |

Es otra mirada del mismo problema: si la S1 empieza a fallar por algo del mes (por ejemplo, la inflación en los
montos), la S3 lo puede mostrar.

---

## Qué mes se usa para qué

### La regla de las clases: siempre dos meses de atraso

La clase de un cliente en el mes m depende de si aparece en m+1 y en m+2:

| Aparece en m+1 | Aparece en m+2 | Clase |
|---|---|---|
| sí o no | sí | CONTINUA |
| no | no (o m+2 todavía no llegó) | BAJA+1 |
| sí | no | BAJA+2 |

Por eso, **cuando llega el mes M, recién ahí el mes M−2 tiene su clase completa**. Con la historia 2019 sola:
201901–201910 tienen clase completa, 201911 solo BAJA+1, 201912 nada.

### Antes del pipeline: elegir las recetas (auto-research, solo datos 2019)

| Para qué | Meses |
|---|---|
| Optuna de la S1 y de la S3: entrena | 201901 – 201904 |
| Optuna: valida | 201906 |
| Juez: se elige la receta (S1 contra el modelo anterior, S3 contra la sombra vieja) | 201907 – 201909 |
| Corte 3,1 %: máximo de las curvas de ganancia del 4m | 201907 – 201909 |
| Modelo de la S2 (en `train`) | 201906 – 201909 |
| Backtest (ver abajo) | 201911, 201912 |

### En producción: cada mes M (la lista en ≤ 15 minutos)

| Llega | S1 y S3 entrenan con (4 meses) | Predice | Se mide la ganancia real de |
|---|---|---|---|
| 202001 | 201908 – 201911 | 202001 | 201911 (backtest) |
| 202002 | 201909 – 201912 | 202002 | 201912 (backtest) |
| 202003 | 201910 – 202001 | 202003 | 202001 |
| 202004 | 201911 – 202002 | 202004 | 202002 |
| 202005 | 201912 – 202003 | 202005 | 202003 |
| 202006 | 202001 – 202004 | 202006 | 202004 |
| **202007** (clase) | 202002 – 202005 | 202007 | 202005 |
| **202008** (clase) | 202003 – 202006 | 202008 | 202006 |
| **202009** (clase) | 202004 – 202007 | 202009 | 202007 |

La S2 entrena siempre con 201906–201909 (no reentrena).

**Los meses 202001–202006 se procesan antes de la clase**, de a uno, como si fueran los meses reales: son el ensayo
del pipeline. **Nunca se usan para elegir hiperparámetros, el porcentaje a contactar ni la receta**: eso se fijó con
2019.

### Backtest: ganancia real desde el primer mes

La primera predicción del pipeline es 202001, así que sin ayuda la primera ganancia real aparecería recién con
202003. En `train` se predicen 201911 y 201912 **como si el pipeline ya hubiera estado funcionando**, con modelos
entrenados solo con meses anteriores. Cuando llega 202001, 201911 tiene clase y el reporte muestra cuánto habría
ganado esa lista; con 202002, lo mismo para 201912. En el reporte figuran como "meses de prueba 2019" y cuentan para
la elección de la principal.

---

## Qué estrategia genera la salida cada mes

Cada mes, después de medir la ganancia real de M−2, el paso `elegir_principal` (`strategies/selection.py`) decide
cuál es la **principal**: la que entrena contra el reloj y genera la lista.

```mermaid
flowchart LR
    M["Llega el mes M<br>(se mide la ganancia real de M−2)"] --> Q1{"En los últimos 3 meses medidos,<br>¿la S3 le ganó a la S1<br>por más de 5 M por mes en promedio?"}
    Q1 -- sí --> B[Principal: S3 · Sombra]
    Q1 -- no --> C[Principal: S1 · Principal]
    B --> Q2{"¿La principal entrenó al menos<br>una semilla a tiempo y sin fallar?"}
    C --> Q2
    Q2 -- sí --> OK[Salida con la principal]
    Q2 -- no --> F[Salida con la S2 · Congelada]
```

- **Si** en los últimos 3 meses medidos la S3 le ganó a la S1 por más de 5 M por mes en promedio, la principal es la
  S3; **si no**, la S1. Con menos de 3 meses medidos de las dos, la S1. (La regla viene del pipeline de Jaqui; se
  apaga poniendo `challenger = ''` en `config/settings.py`.)
- **En cualquiera de los dos casos**, si la principal falla o no llega a entrenar ninguna semilla, la salida la
  genera la S2.
- Las otras predicen después de la salida, para compararlas.
- La decisión y sus números quedan en el mensaje del paso y en la pestaña Estrategias del dashboard.

**Por qué 5 M por mes.** Cada modelo se entrena con una *semilla*, el número que fija el azar del entrenamiento. Con
otra semilla, la ganancia del mes cambia unos 5 M solo por azar. Una ventaja de 5 M o menos puede ser azar;
mantenida durante 3 meses, no.

---

## Flujos (DAG) y qué decide cada chequeo

```powershell
..\.venv\Scripts\python.exe main.py --config config\pc_ksz.json dag      # lista los pasos de cada flujo
```

**setup** (una vez): `cargar_historia` → `calcular_clases` → `perfilar_historia`.

**train** (una vez, offline): `variables_historia` (variables de 201901–201912, r4m y sombra) →
`s2_entrenar_modelo_congelado` (las 10 semillas de la S2 con 201906–201909) → `backtest_2019` (las tres predicen
201911 y 201912). Con todo guardado, se reutiliza completo.

**deshacer** (a mano): `borrar_meses` → `calcular_clases`.

**run** (cada mes):

```mermaid
flowchart TB
    subgraph A["A. Validación, historia, medición y elección de la principal (dentro del límite de 15 min)"]
        direction LR
        F[input/yyyymm.csv] --> S1[1. leer_archivo] --> S2[2. chequear_columnas] --> S3[3. chequear_contenido]
        S3 --> S4[4. agregar_a_historia] --> S5[5. calcular_clases] --> S6[6. medir M−2] --> S7[7. elegir_principal]
    end
    subgraph B["B. Predicción (dentro del límite de 15 min)"]
        direction LR
        S8[8. variables_del_mes] --> S9[9. estrategia principal] --> S10[10. escribir_salida: fin del tiempo límite]
    end
    subgraph C["C. Comparación y cierre (fuera del límite)"]
        direction LR
        S11[11–12. las otras estrategias] --> S13[13. cerrar_mes]
    end
    S5 --> S8
    S7 --> S9
    S10 --> S11
```

Qué hace cada paso:

1. **leer_archivo** (`ingestion/`). Mira el archivo antes de tocar nada: que se llame `<yyyymm>.csv`, que sea el único
   archivo de ese mes, que no se haya procesado ya, que estén en la historia los dos meses anteriores (sin ellos no hay
   lags ni clases) y que no haya meses posteriores. Controla el encabezado (separador coma, que exista) y lo lee con
   exactamente esas columnas: las filas con más o menos campos se apartan. Se queda solo con las filas del mes del
   nombre y con una fila por cliente.
2. **chequear_columnas** (`quality/`). Compara las columnas con las de 2019: las que faltan se crean vacías, las que
   sobran se ignoran, y los valores que no son números (o con decimales en una columna entera) quedan vacíos. Busca
   además columnas que llegaron con los nombres intercambiados, comparando cada cliente con el mes anterior.
3. **chequear_contenido** (`quality/`). Busca variables rotas (un solo valor para todos los clientes), variables con
   muchos más vacíos que en 2019 y variables cuya distribución cambió fuerte contra 2019 (PSI). Solo avisa: los
   arreglos los hace el paso 8.
4. **agregar_a_historia** (`ingestion/`). Guarda el mes en `store/historia/crudo/<yyyymm>.parquet`. Desde acá el mes
   forma parte de la historia.
5. **calcular_clases** (`ingestion/`). Con el mes nuevo, el mes M−2 ya tiene su clase completa (se sabe si cada
   cliente se fue o siguió). Recalcula `clase_ternaria`.
6. **medir_meses_con_clase** (`evaluation/`). Para cada predicción guardada de M−2: ganancia y AUC reales de cada
   estrategia. Es lo que el reporte muestra "dos meses después".
7. **elegir_principal** (`strategies/`). Con la ganancia real de los últimos 3 meses medidos (incluido M−2), decide la
   principal del mes ([la regla](#qué-estrategia-genera-la-salida-cada-mes)) y ordena los pasos siguientes: la
   principal primero, contra el reloj; las demás después. Si este paso falla, queda la S1, con un aviso.
8. **variables_del_mes** (`features/`). Prepara las variables del mes nuevo: arregla las rotas (valor del mes
   anterior) y arma las dos recetas, r4m y sombra, con lags y deltas leyendo M−1 y M−2 ya guardados.
9. **estrategia principal** (`strategies/` + `modeling/`). Reentrena con los 4 meses M−5 a M−2 sus 10 semillas
   fijas, mientras entren en el tiempo, predice el mes y marca `enviar = 1` para el 3,1 % de mayor score.
10. **escribir_salida**. Escribe `output/churn_<yyyymm>.csv` con la lista de la principal (o de la S2, si la
    principal falló o no entrenó ninguna semilla). **Acá para el reloj de 15 minutos.**
11. y 12. **las otras estrategias**. Después de la salida, la S2 predice con su modelo de 201906–201909 y la S3 se
    reentrena con hasta 8 semillas, sin empezar una que termine después de 14,5 min desde el inicio del mes. Sirven
    para compararlas en el reporte y para la regla del paso 7.
13. **cerrar_mes** (`evaluation/`). Registra el archivo como procesado y controla que la salida se haya entregado en
    15 minutos (y avisa si el mes completo, con las comparaciones, pasó de 15 minutos).

El paso 8 no depende de los pasos 6 y 7: necesita solo el paso 5. Los pasos 6 y 7 tardan menos de un segundo. Cada
paso escribe su estado en la base y el dashboard lo muestra en vivo (el mismo diagrama está en la pestaña
Metodología).

| Chequeo | Decisión |
|---|---|
| El nombre no es `<mes>.csv` con el mes en un formato estándar: `202007.csv` (el de la consigna), `072020.csv`, `2020-07.csv`, `2020_07.csv`, `07-2020.csv`, `07_2020.csv`, `2020-07-01.csv`, `20200701.csv`; extensión `.csv` o `.CSV` | con otro formato aceptado: se toma el mes, aviso. Sin mes reconocible (`agosto.csv`, `202007 (1).csv`, `01-07-2020.csv`): se detiene (el dashboard no lo ofrece; `run` sin archivo lo ignora) |
| Más de un archivo en `input/` para el mismo mes (`202007.csv` y `2020-07.csv`) | se detiene: dejar uno solo (el dashboard marca el mes con !) |
| El archivo ya se procesó | se detiene (salvo `--force`) |
| Ya hay meses posteriores en la historia | se detiene (ver `deshacer`) |
| El mes ya está en la historia, cargado desde otro archivo | se detiene; el dashboard ofrece **Reemplazar** (`--force`) |
| Faltan M−1 o M−2 en la historia | se detiene: primero deben procesarse |
| El encabezado tiene una sola columna | se detiene: el separador no es coma (dice cuál parece) |
| La primera fila son datos | se detiene: el archivo no tiene encabezado |
| Nombre de columna con otras mayúsculas o espacios (` Cliente_Edad`) | se toma como la columna de 2019, aviso |
| Una columna aparece dos veces en el encabezado | se usa la primera, aviso |
| Filas con más o menos campos que el encabezado (comas decimales sin comillas, filas cortadas) | hasta el 1 % de las filas: van a `store/cuarentena/<mes>_lineas.csv`, **grave**, el mes sigue; más del 1 %: se detiene |
| `foto_mes` en otro formato estándar: `2020-07`, `2020/07`, `07-2020`, `07/2020`, `072020`, `2020-07-01`, `20200701` (año 2000–2099, mes 1–12) | se convierte a `202007`, aviso. No se aceptan formatos ambiguos o raros (`01/07/2020`, `2020.07`, `jul-2020`): esas filas cuentan como de otro mes |
| `foto_mes` trae otros meses además de M | se quedan las filas de M, aviso |
| `foto_mes` no trae M | se detiene, con los meses que trae |
| Número de cliente inválido (vacío, texto, con decimales, no positivo) | la fila va a `store/cuarentena/<mes>.csv` con su motivo, **grave**; el mes sigue (se detiene solo si no queda ninguna fila) |
| Número de cliente en notación científica (`4.8e+07`) | se convierte a entero; aviso con cuántos no estaban el mes anterior (pueden haber perdido dígitos) |
| Clientes repetidos | se queda la primera fila de cada cliente, aviso |
| Falta una columna original | se crea vacía, aviso (grave si es de las 20 más importantes del modelo) |
| Sobra una columna | se ignora, aviso |
| Valores no numéricos (o infinitos) en una columna numérica | quedan vacíos, aviso |
| Valores con decimales en una columna entera en 2019 (`3.5` en `cproductos`; `3.0` sirve) | quedan vacíos (no se redondean), aviso |
| Dos columnas con los nombres intercambiados (cada una se parece más a la otra del mes anterior que a sí misma; muestra de 30.000 clientes, correlación de rangos; contra M−2 si la variable está rota en M−1) | aviso (grave si alguna es de las 20 más importantes); no se corrigen. Calibrado con 201901–202006: brecha real máxima 0,005; intercambios simulados 0,08–0,68; umbral 0,05 |
| Variable rota (un solo valor en el mes) | aviso (grave si es de las 20 más importantes); las tres estrategias la arreglan con el valor del mes anterior |
| Faltantes inesperados (10 puntos más que el máximo de 2019) | aviso; LightGBM maneja los vacíos |
| PSI > 0,25 contra 201901–201910 | aviso; la S1 se reentrena con los 4 meses más recientes y la S3 divide los montos por la mediana del mes |
| A la principal no le alcanza el tiempo para sus 10 semillas | sigue con las que entrenó, aviso; si no entrenó ninguna, usa el modelo de la S2 (grave) |
| A la S3 no le alcanzan los 14,5 min para sus 8 semillas | predice con las que entrenó, aviso; si no entrenó ninguna, no predice ese mes (aviso) |
| Falla la principal | la salida la genera la S2, grave |
| Falla otra estrategia | aviso; la salida ya estaba escrita |
| La salida se entrega después de los 15 minutos | grave |
| El mes completo (con las comparaciones) pasa de los 15 minutos | grave |

Cada paso es reutilizable: si lo que produce ya está guardado, no se recalcula. Si una corrida se corta a la mitad,
volver a lanzarla sigue desde donde quedó (por ejemplo, las semillas ya entrenadas se leen de disco).

---

## Semillas y tiempo

La consigna pide la lista **en 15 minutos desde que se copia el archivo en `input/`**. El reloj del pipeline empieza
al arrancar la corrida del mes.

- **S1 (principal):** 10 semillas fijas (100–109). Antes de empezar cada semilla calcula si termina antes del límite
  (15 min menos 2 de reserva para escribir la salida); si no entra, no la empieza, predice con las que tiene y avisa.
  En la PC de KSZ una semilla tarda ≈ 26–36 s, así que entran las 10 con margen.
- **S2:** no entrena en producción: predice con sus 10 semillas guardadas (≈ 20 s).
- **S3:** hasta 8 semillas (100–107), **después** de entregar la salida. No empieza una semilla que terminaría después
  de los 14,5 min desde el inicio del mes; predice con las que tenga y avisa si no llegó a las 8.
- Los modelos se guardan: si una corrida se corta, al relanzarla las semillas ya entrenadas se leen de disco.

Las semillas son siempre las mismas (100, 101, …): con los mismos datos, el pipeline da exactamente la misma lista.

---

## Almacenamiento

Todo se calcula una sola vez y se guarda; lo que ya está, se lee. En la PC de KSZ, en
`C:\Users\keila\datos\pipeline\store` (fuera de OneDrive y fuera de git).

```
store/
├── historia/
│   ├── crudo/<yyyymm>.parquet      cada mes tal como llegó (+ .json con el hash del archivo de origen)
│   ├── esquema.json                columnas y tipos de referencia (2019)
│   └── clases.parquet              clase_ternaria de cada cliente y mes
├── referencia/calidad.json         tramos del PSI y "variación normal" de cada variable (2019)
├── features/
│   ├── reparado/<yyyymm>.parquet   el mes con las variables rotas reparadas (común a las dos recetas)
│   ├── r4m/<yyyymm>.parquet        variables de la S1 y la S2 (lo que lee LightGBM)
│   └── sombra/<yyyymm>.parquet     variables de la S3
├── modelos/<estrategia>/...        modelos de LightGBM por semilla (+ .json con tiempo y filas)
├── scores/<estrategia>/<yyyymm>.parquet   score y enviar de cada cliente
├── cuarentena/                     filas apartadas por número de cliente inválido o mal formadas
├── pipeline.sqlite                 corridas, pasos (avance en vivo), alertas, archivos procesados, perfil de
│                                   variables, predicciones, ganancia real, curvas, importancia
└── logs/pipeline.log
```

- **Parquet por mes**: cada mes se escribe una vez y no se toca más. Para el mes nuevo solo se leen los dos anteriores.
- **SQLite**: viene con Python, y el dashboard la lee mientras el pipeline escribe.
- Toda escritura es atómica (archivo temporal + renombre): un corte no deja archivos a medio escribir.

---

## Dashboard

Cada pestaña empieza con una línea que dice para qué sirve. Los resultados de los chequeos usan los términos
estándar: Passed, Warning, Critical, Blocked (el mes no se procesó), Not run. Las estrategias se muestran con sus
nombres (S1 · Principal, S2 · Congelada, S3 · Sombra); los nombres internos solo aparecen en la tabla de pasos de Metodología.

Se abre solo con `run` y `train` (o con `main.py --config config\pc_ksz.json dashboard`). Desde la pestaña Ejecución también se puede procesar
un mes (lanza `main.py run input/<yyyymm>.csv`). La pestaña Ejecución se actualiza cada 2 segundos y el resto cada 10,
así el resultado de un mes aparece al terminar la corrida. Si se cambia `config/settings.py`, hay que reiniciar el
dashboard: Streamlit no vuelve a leer la configuración.

| Pestaña | Qué muestra |
|---|---|
| Ejecución | estado de cada mes (✓ procesado, ✗ falló, ⟳ procesando, ○ sin procesar, ↻ en `input/` hay una versión distinta de la procesada); selector de los meses de `input/`. Un mes con otra versión en `input/` ofrece **Reemplazar** (si no hay meses posteriores; si los hay, indica cómo deshacer). Desplegable **Volver atrás**: deshace desde el mes elegido, con confirmación. Un mes procesado muestra con qué estrategia se generó la salida, en cuántos minutos, y la tabla de chequeos (resultado, qué se encontró, qué se decidió). Un mes nuevo se puede procesar con un botón: muestra el paso en curso (y qué semilla se entrena), el reloj hasta la salida y los avisos a medida que aparecen. Un mes que no se puede procesar muestra el motivo. Detalle técnico de los pasos, en un desplegable |
| Calidad de datos | variables rotas y con PSI alto mes a mes; para el mes elegido, por cada chequeo: qué pasó y cómo se abordó, con la lista de variables (rotas, con más vacíos, con cambio fuerte, si son en pesos y si están entre las 20 más importantes) |
| Estrategias | qué es cada estrategia (en viñetas, con sus semillas); el diagrama de cuándo genera la salida cada una, con los números de la regla al día; ganancia y AUC reales por mes; curva de ganancia de un mes con el porcentaje usado; coincidencia entre las listas |
| Resultados | qué se entregó cada mes (estrategia de la salida, contactados) y su ganancia real cuando se conoce (M−2), con la de las otras estrategias para comparar, la mejor del mes, los BAJA+2 y la ganancia ideal; aparte, los meses de prueba 2019 |
| Modelo | para auditar el modelo de cada estrategia: su receta, de dónde salieron los hiperparámetros (auto-research 2019) y sus valores; semillas y meses de entrenamiento de cada mes; variables más importantes |
| Metodología | el diagrama de los pasos de cada mes y qué hace cada uno (con su nombre en el código); qué mes se usa para qué; qué hace cada estrategia y cuándo es principal; qué decide cada chequeo |

**Qué se sabe en el día** (sin clase): cuántos clientes se contactan, alertas, drift, coincidencia entre estrategias.
**Qué se sabe dos meses después** (con clase): ganancia y AUC reales, curva de ganancia; con eso se decide la
principal de los meses siguientes.

---

**Cambios nuestros sobre el dashboard de Jaqui:** nombres de nuestras estrategias; la pestaña Modelo muestra la receta
y el origen de los hiperparámetros en lugar de la búsqueda de Optuna, el rolling y el test 2019-10 (que acá no
existen); Metodología describe nuestras estrategias y los meses del auto-research.

---

## Tiempos medidos

En la PC de KSZ (Windows 11, 12 hilos), con los datos reales. Se completa con el ensayo 202001–202006.

| | Tiempo |
|---|---|
| `setup` (historia 2019 + perfil) | 1,2 min |
| `train` (variables 2019 r4m y sombra, S2 con 10 semillas, backtest 201911–12) | 20,8 min |

**Cada mes (`run`), ensayo 202001–202006 del 10/12/2026:**

| Mes | Salida entregada | Mes completo | S1: semillas (tiempo) | S3: semillas (tiempo) |
|---|---|---|---|---|
| 202001 | 6,7 min | 12,6 min | 10 (362 s) | 8 (337 s) |
| 202002 | 6,5 min | 12,9 min | 10 (353 s) | 8 (361 s) |
| 202003 | 6,7 min | 12,6 min | 10 (361 s) | 8 (336 s) |
| 202004 | 6,5 min | 12,5 min | 10 (351 s) | 8 (339 s) |
| 202005 | 6,6 min | 12,8 min | 10 (355 s) | 8 (349 s) |
| 202006 | 6,5 min | 12,7 min | 10 (352 s) | 8 (347 s) |

Ningún mes pasó de 15 minutos ni usó el respaldo. La ganancia real al 3,1 % de la S1 es idéntica a la de
`pipeline_0` en todos los meses medidos (201911–202004).

---

## Cómo agregar una estrategia

1. Crear `strategies/<nombre>/recipe.py` con una clase que herede de `Strategy` (`strategies/core.py`) y defina
   `train_months`, `backtest_months` y `offline_steps`, además de `label` (el nombre que ve el usuario) y `bullets`
   (su descripción en viñetas para el dashboard).
2. Agregarla en `strategies/__init__.py` (`_registry`) y en `config/settings.py` (`strategies`). Si pasa a disputar la
   salida, ajustar `champion` (la principal por defecto) o `challenger` (la que la reemplaza si le gana por más de
   `switch_margin_per_month` en los últimos `switch_months` meses medidos).
3. Correr `main.py --config config\pc_ksz.json train`: solo se ejecutan los pasos nuevos (lo demás se reutiliza). Reiniciar el dashboard.
