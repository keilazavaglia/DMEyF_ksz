"""Prueba de semillas (01/12/2026): ¿cuántas semillas conviene promediar en el modelo del pipeline?

Qué hace:
- Simula el pipeline con ventana móvil de 4 meses: para predecir el mes T entrena T-5 .. T-2
  (201908 <- 201903-06, 201909 <- 201904-07, 201910 <- 201905-08).
- Receta de las iteraciones 69 y 73 del auto-research (mismas variables, hiperparámetros de la 7, peso 2
  para BAJA+2, undersampling por árbol r = 0,1). La única diferencia entre 69 y 73 es la cantidad de
  árboles (568 contra 400). Como LightGBM arma los árboles uno detrás del otro, con la misma semilla los
  primeros 400 árboles del 69 SON el modelo 73: entrenamos 568 árboles una vez y predecimos con 400 y 568.
- 30 semillas (100 a 129) por mes. Guarda las 30 predicciones de cada modelo en un .npz por mes.
- La clase se calcula por presencia (igual que preparar_datos.py) y se verifica contra los archivos
  que ya existen.

Uso:  python semillas/entrenar_semillas.py            (desde py/auto_research)
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]           # py/auto_research
SALIDA = Path(__file__).resolve().parent / 'resultados'
MESES_OBJETIVO = [201908, 201909, 201910]
N_SEMILLAS = 30
SEMILLA_BASE = 100
ARBOLES = {'it073': 400, 'it069': 568}

# Reutilizamos las funciones del script 73 (variables, parámetros de LightGBM): así la receta es la misma.
spec = importlib.util.spec_from_file_location('it073', RAIZ / 'iteraciones' / '073' / 'script.py')
it = importlib.util.module_from_spec(spec)
spec.loader.exec_module(it)


def log(texto):
    linea = f'{time.strftime("%Y-%m-%d %H:%M:%S")}  {texto}'
    print(linea, flush=True)
    with open(SALIDA / 'progreso.txt', 'a', encoding='utf-8') as f:
        f.write(linea + '\n')


def clase_por_presencia(meses_df):
    """BAJA+1: está en m y no en m+1. BAJA+2: está en m y m+1, no en m+2. Si no, CONTINUA."""
    clases = {}
    meses = sorted(meses_df)
    for m in meses:
        m1, m2 = it.mes_menos(m, -1), it.mes_menos(m, -2)
        if m2 not in meses_df:
            continue                                 # sin futuro suficiente
        ids = meses_df[m].index
        en_1 = ids.isin(meses_df[m1].index)
        en_2 = ids.isin(meses_df[m2].index)
        clases[m] = pd.Series(np.where(~en_1, 'BAJA+1', np.where(~en_2, 'BAJA+2', 'CONTINUA')), index=ids)
    return clases


def main():
    SALIDA.mkdir(exist_ok=True)
    hp = json.loads((RAIZ / it.ARCHIVO_HIPERPARAMETROS).read_text())
    meses_df = it.leer_meses(RAIZ / 'datos_final', list(range(201901, 201911)))
    # La clase de 201909 y 201910 necesita saber quién está en 201911 y 201912: esos meses no están en
    # datos_final, así que leemos solo los números de cliente del parquet original de 2019.
    ids = pd.read_parquet('C:/Users/keila/datos/competencia_02_2019.parquet',
                          columns=['numero_de_cliente', 'foto_mes'])
    presencia = {m: pd.DataFrame(index=pd.Index(g['numero_de_cliente'].to_numpy(), name='numero_de_cliente'))
                 for m, g in ids[ids['foto_mes'] >= 201911].groupby('foto_mes')}
    clases = clase_por_presencia({**meses_df, **presencia})

    # Verificación: la clase calculada coincide con la que ya estaba guardada.
    for m in range(201901, 201907):
        assert (clases[m] == meses_df[m]['clase_ternaria'].reindex(clases[m].index)).all(), m
    for m in MESES_OBJETIVO:
        carpeta = 'evaluacion' if m == 201908 else 'evaluacion_final'
        ref = pd.read_parquet(RAIZ / carpeta / f'clase_{m}.parquet').set_index('numero_de_cliente')
        assert (clases[m] == ref['clase_ternaria'].reindex(clases[m].index)).all(), m
    log('Clase por presencia verificada contra los archivos guardados.')

    for T in MESES_OBJETIVO:
        if (SALIDA / f'pred_{T}.npz').exists():
            log(f'{T}: ya estaba, sigo.')
            continue
        ventana = [it.mes_menos(T, k) for k in (5, 4, 3, 2)]
        X_tr, y_tr, w_tr = [], [], []
        for m in ventana:
            X_tr.append(it.armar_variables(meses_df, m))
            y_tr.append((clases[m].isin(it.CLASES_POSITIVAS)).astype('int8'))
            w_tr.append(np.where(clases[m].to_numpy() == 'BAJA+2', it.PESO_BAJA2, 1.0).astype(np.float32))
        X_tr = pd.concat(X_tr)
        nombres = list(X_tr.columns)
        dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                             weight=np.concatenate(w_tr), feature_name=nombres,
                             params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                             free_raw_data=True).construct()
        n_filas = len(X_tr)
        del X_tr
        X_pred = it.armar_variables(meses_df, T)[nombres].to_numpy(np.float32)
        log(f'{T}: train {ventana}, {n_filas:,} filas, {len(nombres)} variables.')

        preds = {k: np.zeros((N_SEMILLAS, len(X_pred)), dtype=np.float32) for k in ARBOLES}
        tiempos = []
        for i in range(N_SEMILLAS):
            t0 = time.perf_counter()
            modelo = lgb.train(it.parametros_lgb(hp, SEMILLA_BASE + i), dtrain,
                               num_boost_round=max(ARBOLES.values()))
            t_fit = time.perf_counter() - t0
            for k, n in ARBOLES.items():
                preds[k][i] = modelo.predict(X_pred, num_iteration=n)
            tiempos.append(t_fit)
            log(f'{T}: semilla {i + 1}/{N_SEMILLAS} en {t_fit:.0f} s')
        np.savez_compressed(SALIDA / f'pred_{T}.npz', ids=meses_df[T].index.to_numpy(),
                            y=(clases[T] == 'BAJA+2').to_numpy().astype(np.int8),
                            tiempos_568=np.array(tiempos), **preds)
    log('Listo.')


if __name__ == '__main__':
    sys.exit(main())
