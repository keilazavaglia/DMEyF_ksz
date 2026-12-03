"""Optuna chico desde el 73: busca juntos max_depth, num_leaves, min_data_in_leaf y la cantidad de árboles
(plan.md de esta carpeta). Todo lo demás fijo como en el 73 (lr 0,0101, ff 0,463, bagging 0,732/0,0732,
BAJA+2 = 2, 602 variables).

Dos modos, siempre de a uno:

  buscar     30 intentos, 1 semilla (100). El intento 0 es el 73 tal cual (enqueue). Cada intento entrena
             hasta 1.200 árboles UNA vez y mide la ganancia meseta cortando en 400, 500, ..., 1.200 árboles;
             el valor del intento es el mejor corte.
             --objetivo interno (recomendado): train 201903-04, valida 201906 (como eligió Optuna los del 73).
             --objetivo 2019: media de julio, agosto y septiembre (train 201902-05 y 201903-06).
  confirmar  el mejor intento con 10 semillas (100-109) contra el 73 con las mismas 10 semillas
             (guardado por la prueba de bagging en C:/Users/keila/datos/bagging_bajas/73), regla de 3 meses.
             Octubre (201910) no se predice.

Uso (desde py):
  .venv/Scripts/python.exe -u auto_research/optuna_forma/buscar.py buscar --objetivo interno
  .venv/Scripts/python.exe -u auto_research/optuna_forma/buscar.py confirmar --objetivo interno
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import optuna
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ.parent / 'exploratorio_2020' / 'rotas_reparar'))
import reparar as rp                                           # noqa: E402  (carga el script del 73: rp.mod, rp.HP)
import rotura_inducida as ri                                   # noqa: E402  (clases_2019)

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402

N_INTENTOS = 30
SEMILLA_BUSQUEDA = 100
SEMILLAS_CONFIRMA = list(range(100, 110))
CORTES = list(range(400, 1201, 100))                           # cantidad de árboles evaluada en cada intento
MAX_DEPTH = [-1, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]
NUM_LEAVES = (32, 256)                                         # log; el 73 usa 122
MIN_DATA = (40, 1000)                                          # log; el 73 usa 138
VENTANAS = {'interno': {'int': ([201903, 201904], [201906])},
            '2019': {'julio': ([201902, 201903, 201904, 201905], [201907]),
                     'ago_sep': ([201903, 201904, 201905, 201906], [201908, 201909])}}
CONFIRMA = {'julio': ([201902, 201903, 201904, 201905], [201907]),
            'ago_sep': ([201903, 201904, 201905, 201906], [201908, 201909])}
REF_73 = Path('C:/Users/keila/datos/bagging_bajas/73')        # 73 con semillas 100-109
SALIDA = Path('C:/Users/keila/datos/optuna_forma')
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900


def armar(train, meses, clases):
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = rp.mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any()
        X_tr.append(X)
        y_tr.append(cl.isin(rp.mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    dtrain = rp.lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                            weight=np.concatenate(w_tr), feature_name=nombres,
                            params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                            free_raw_data=True).construct()
    del X_tr
    X_m = {}
    for m in meses:
        X = rp.mod.armar_variables(meses_df, m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return dtrain, X_m


def params(hp, semilla):
    p = rp.mod.parametros_lgb({**rp.HP, 'num_leaves': hp['num_leaves'],
                               'min_data_in_leaf': hp['min_data_in_leaf']}, semilla)
    p['max_depth'] = int(hp['max_depth'])
    return p


def buscar(objetivo):
    clases = ri.clases_2019()
    datos = {k: armar(tr, me, clases) for k, (tr, me) in VENTANAS[objetivo].items()}
    clase_mes = {m: clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
                 for _, X_m in datos.values() for m in X_m}
    carpeta = AQUI / objetivo
    carpeta.mkdir(exist_ok=True)

    def intento(trial):
        hp = {'max_depth': trial.suggest_categorical('max_depth', MAX_DEPTH),
              'num_leaves': trial.suggest_int('num_leaves', *NUM_LEAVES, log=True),
              'min_data_in_leaf': trial.suggest_int('min_data_in_leaf', *MIN_DATA, log=True)}
        t = time.perf_counter()
        gan = {k: [] for k in CORTES}                          # por corte: ganancia de cada mes
        for dtrain, X_m in datos.values():
            modelo = rp.lgb.train(params(hp, SEMILLA_BUSQUEDA), dtrain, num_boost_round=max(CORTES))
            for m, (ids, X) in X_m.items():
                # Puntaje crudo acumulado por tramos (0-400, 400-500, ...): cada árbol se evalúa una sola vez.
                # La ganancia solo depende del orden, y el puntaje crudo ordena igual que la probabilidad.
                crudo, desde = 0.0, 0
                for k in CORTES:
                    crudo = crudo + modelo.predict(X, start_iteration=desde, num_iteration=k - desde,
                                                   raw_score=True)
                    desde = k
                    prob = 1 / (1 + np.exp(-crudo))
                    r = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids, 'prob': prob}), clase_mes[m])
                    gan[k].append(r['ganancia_meseta'])
        media = {k: float(np.mean(v)) for k, v in gan.items()}
        mejor_k = max(media, key=media.get)
        trial.set_user_attr('arboles', mejor_k)
        trial.set_user_attr('ganancia_por_corte', media)
        trial.set_user_attr('segundos', round(time.perf_counter() - t))
        print(f'intento {trial.number}: {hp} -> {mejor_k} árboles, {media[mejor_k] / 1e6:.2f} M '
              f'({time.perf_counter() - t:.0f} s)', flush=True)
        return media[mejor_k]

    estudio = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=12345))
    estudio.enqueue_trial({'max_depth': -1, 'num_leaves': 122, 'min_data_in_leaf': 138})   # intento 0 = el 73
    guardar = lambda est, _t: est.trials_dataframe().to_csv(carpeta / 'intentos.csv', index=False)  # noqa: E731
    estudio.optimize(intento, n_trials=N_INTENTOS, callbacks=[guardar])

    mejor = estudio.best_trial
    t0 = estudio.trials[0]
    res = {'objetivo': objetivo, **mejor.params, 'arboles': mejor.user_attrs['arboles'],
           'valor': mejor.value, 'intento': mejor.number,
           'valor_73_mismo_criterio': t0.value, 'arboles_73_mismo_criterio': t0.user_attrs['arboles'],
           'ganancia_73_a_400': t0.user_attrs['ganancia_por_corte'][400]}
    (carpeta / 'mejor.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def pred_73(m):
    arr = np.load(REF_73 / f'semillas_{m}.npy')
    ids = pd.read_csv(REF_73 / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def confirmar(objetivo):
    mejor = json.loads((AQUI / objetivo / 'mejor.json').read_text(encoding='utf-8'))
    if mejor['intento'] == 0 or (mejor['max_depth'] == -1 and mejor['num_leaves'] == 122
                                 and mejor['min_data_in_leaf'] == 138 and mejor['arboles'] == 400):
        print('El mejor intento es el 73: no hay nada que confirmar.', flush=True)
        return
    clases = ri.clases_2019()
    preds = {}
    for nombre, (tr, me) in CONFIRMA.items():
        t = time.perf_counter()
        dtrain, X_m = armar(tr, me, clases)
        suma = {m: 0 for m in X_m}
        for s in SEMILLAS_CONFIRMA:
            modelo = rp.lgb.train(params(mejor, s), dtrain, num_boost_round=int(mejor['arboles']))
            for m, (ids, X) in X_m.items():
                suma[m] = suma[m] + modelo.predict(X) / len(SEMILLAS_CONFIRMA)
        for m, (ids, X) in X_m.items():
            preds[m] = pd.DataFrame({'numero_de_cliente': ids, 'prob': suma[m]})
            (SALIDA / objetivo).mkdir(parents=True, exist_ok=True)
            preds[m].to_csv(SALIDA / objetivo / f'pred_{m}.csv', index=False)
        print(f'{nombre}: {time.perf_counter() - t:.0f} s', flush=True)

    fila = {'hiperparametros': mejor}
    for m in MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = preds[m], pred_73(m)
        en, evv = ev.evaluar(pn, c), ev.evaluar(pv, c)
        fila[f'delta_{m}'] = en['ganancia_meseta'] - evv['ganancia_meseta']
        fila[f'delta_3900_{m}'] = gan_corte(pn, c) - gan_corte(pv, c)
        fila[f'delta_top5k_{m}'] = top_bajas(pn, c) - top_bajas(pv, c)
        fila[f'auc_{m}'] = en['auc']
        fila[f'auc_73_{m}'] = evv['auc']
    d = [fila[f'delta_{m}'] for m in MESES]
    fila['delta_media'] = float(np.mean(d))
    fila['delta_3900_media'] = float(np.mean([fila[f'delta_3900_{m}'] for m in MESES]))
    fila['delta_top5k_media'] = float(np.mean([fila[f'delta_top5k_{m}'] for m in MESES]))
    if all(x > 0 for x in d) and fila['delta_media'] >= MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'mantenido'
    elif abs(fila['delta_media']) < MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'empate'
    else:
        fila['resultado'] = 'descartado'
    (AQUI / objetivo / 'resultado.json').write_text(json.dumps(fila, indent=1), encoding='utf-8')
    print(json.dumps(fila, indent=1), flush=True)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('modo', choices=['buscar', 'confirmar'])
    a.add_argument('--objetivo', choices=['interno', '2019'], default='interno')
    a = a.parse_args()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    (buscar if a.modo == 'buscar' else confirmar)(a.objetivo)
