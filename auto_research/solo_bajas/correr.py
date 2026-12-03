"""Modelo solo con bajas (BAJA+2 contra BAJA+1), combinado con el 73 (plan.md de esta carpeta).

Etapas, siempre de a una:
  etapa1   Ajusta el modelo de bajas por su cuenta: Optuna (40 intentos, TPE semilla fija), validación
           dejando un mes afuera sobre las bajas de 201903-06 (4 pliegues), medido por AUC BAJA+2 vs BAJA+1.
           Sin undersampling (todas las bajas en cada árbol, bagging común). El intento 0 es la receta de la it 30.
           Julio-septiembre no se usan.
  etapa1b  Elige el exponente a de la combinación  puntaje = P(baja) x P(BAJA+2 | baja)^a  en 201906:
           73 entrenado con 201903-04 (5 semillas) y modelo de bajas con las bajas de 201903-04.
           a en {0; 0,25; 0,5; 0,75; 1}. a = 0 es el 73 solo.
  etapa2   El modelo de bajas con 10 semillas (100-109) en cada ventana (julio: 201902-05; agosto y septiembre:
           201903-06), combinado con el 73 de 10 semillas guardado, contra el 73. Regla de 3 meses.
           Octubre (201910) no se predice.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/solo_bajas/correr.py etapa1   (después etapa1b, etapa2)
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import optuna
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ.parent / 'exploratorio_2020' / 'rotas_reparar'))
import reparar as rp                                           # noqa: E402
import rotura_inducida as ri                                   # noqa: E402

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402

lgb = rp.lgb
MESES_CV = [201903, 201904, 201905, 201906]
N_INTENTOS = 40
N_INTENTOS_RF = 30
K_RF = 60                                                      # variables para el Random Forest
EMPATE_AUC = 0.005                                             # si el RF no supera al LightGBM por esto, gana LightGBM
AUC_MINIMO = 0.60                                              # si la etapa 1 no llega, se frena
EXPONENTES = [0, 0.25, 0.5, 0.75, 1]
SEMILLAS = list(range(100, 110))
REF_73 = Path('C:/Users/keila/datos/bagging_bajas/73')
SALIDA = Path('C:/Users/keila/datos/solo_bajas')
VENTANAS = {'julio': ([201902, 201903, 201904, 201905], [201907]),
            'ago_sep': ([201903, 201904, 201905, 201906], [201908, 201909])}
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900
DSP = {'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}
RECETA_IT30 = {'num_leaves': 15, 'learning_rate': 0.05, 'min_data_in_leaf': 50, 'feature_fraction': 0.5,
               'bagging_fraction': 0.8, 'lambda_l2': 0.0, 'arboles': 300}


def leer(meses_variables, clases):
    """Variables del 73 para cada mes pedido. Devuelve {mes: (X DataFrame, clase alineada)}."""
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in meses_variables for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    salida = {}
    for m in meses_variables:
        X = rp.mod.armar_variables(meses_df, m)
        cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(X.index)
        salida[m] = (X, cl)
    return salida


def solo_bajas(datos, meses):
    X = pd.concat([datos[m][0][datos[m][1].isin(['BAJA+1', 'BAJA+2']).to_numpy()] for m in meses])
    cl = pd.concat([datos[m][1][datos[m][1].isin(['BAJA+1', 'BAJA+2'])] for m in meses])
    return X, (cl == 'BAJA+2').astype('int8').to_numpy()


def params_bajas(hp, semilla):
    return {'objective': 'binary', 'metric': 'auc', 'verbosity': -1, 'seed': semilla, 'deterministic': True,
            'force_col_wise': True, 'num_leaves': int(hp['num_leaves']), 'learning_rate': hp['learning_rate'],
            'min_data_in_leaf': int(hp['min_data_in_leaf']), 'feature_fraction': hp['feature_fraction'],
            'bagging_fraction': hp['bagging_fraction'], 'bagging_freq': 1, 'lambda_l2': hp['lambda_l2']}


def entrenar_bajas(X, y, hp, semilla):
    d = lgb.Dataset(X.to_numpy(np.float32), label=y, feature_name=list(X.columns), params=DSP)
    return lgb.train(params_bajas(hp, semilla), d, num_boost_round=int(hp['arboles']))


def seleccionar(X, y):
    """Variables para el Random Forest: las K_RF de mayor importancia (gain) de un LightGBM de bajas con la receta
    de la it 30, entrenado SOLO con las filas de entrenamiento que se le pasan (dentro de cada pliegue)."""
    mo = entrenar_bajas(X, y, RECETA_IT30, 100)
    imp = pd.Series(mo.feature_importance('gain'), index=X.columns).sort_values(ascending=False)
    return list(imp.index[:K_RF])


def entrenar_rf(X, y, hp, semilla):
    # Los nulos quedan como nulos: el RF de scikit-learn (>= 1.4) los maneja en cada corte mandándolos al lado
    # que más gana, como LightGBM. No se imputa.
    rf = RandomForestClassifier(n_estimators=hp['n_estimators'], max_features=hp['max_features'],
                                min_samples_leaf=hp['min_samples_leaf'], max_samples=hp['max_samples'],
                                max_depth=hp['max_depth'], class_weight=None, n_jobs=-1, random_state=semilla)
    return rf.fit(X.to_numpy(np.float32), y)


def ajustar(Xtr, ytr, e1, semilla):
    """Entrena el ganador de la etapa 1 con (Xtr, ytr). Devuelve una función que predice P(BAJA+2 | baja)."""
    if e1['ganador'] == 'lgbm':
        mo = entrenar_bajas(Xtr, ytr, e1['lgbm'], semilla)
        cols = list(Xtr.columns)
        return lambda X: mo.predict(X[cols].to_numpy(np.float32))
    cols = seleccionar(Xtr, ytr)
    rf = entrenar_rf(Xtr[cols], ytr, e1['rf'], semilla)
    return lambda X: rf.predict_proba(X[cols].to_numpy(np.float32))[:, 1]


def buscar_rf(pliegues_df):
    """Optuna para el RF con la misma validación (dejar un mes afuera). La selección de variables es por pliegue."""
    sel = [(seleccionar(Xtr, ytr), Xtr, ytr, Xva, yva) for Xtr, ytr, Xva, yva in pliegues_df]

    def intento(trial):
        hp = {'n_estimators': 500,
              'max_features': trial.suggest_float('max_features', 0.05, 0.6),
              'min_samples_leaf': trial.suggest_int('min_samples_leaf', 2, 100, log=True),
              'max_samples': trial.suggest_float('max_samples', 0.3, 1.0),
              'max_depth': trial.suggest_categorical('max_depth', [None, 6, 10, 15, 25])}
        aucs = [roc_auc_score(yva, entrenar_rf(Xtr[c], ytr, hp, 100).predict_proba(Xva[c].to_numpy(np.float32))[:, 1])
                for c, Xtr, ytr, Xva, yva in sel]
        trial.set_user_attr('auc_por_pliegue', aucs)
        print(f'RF intento {trial.number}: {hp} -> AUC {np.mean(aucs):.4f}', flush=True)
        return float(np.mean(aucs))

    est = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=12345))
    est.optimize(intento, n_trials=N_INTENTOS_RF)
    est.trials_dataframe().to_csv(AQUI / 'etapa1_intentos_rf.csv', index=False)
    b = est.best_trial
    return {**b.params, 'n_estimators': 500, 'auc': b.value, 'auc_por_pliegue': b.user_attrs['auc_por_pliegue'],
            'variables_por_pliegue': [c for c, *_ in sel]}


def etapa1():
    clases = ri.clases_2019()
    datos = leer(MESES_CV, clases)
    pliegues, pliegues_df = [], []
    for m in MESES_CV:
        Xtr, ytr = solo_bajas(datos, [x for x in MESES_CV if x != m])
        Xva, yva = solo_bajas(datos, [m])
        pliegues_df.append((Xtr, ytr, Xva, yva))
        pliegues.append((lgb.Dataset(Xtr.to_numpy(np.float32), label=ytr, params=DSP).construct(),
                         Xva.to_numpy(np.float32), yva))
    print('Bajas por mes:', {m: int(solo_bajas(datos, [m])[0].shape[0]) for m in MESES_CV},
          'BAJA+2 share:', {m: round(float(solo_bajas(datos, [m])[1].mean()), 3) for m in MESES_CV}, flush=True)

    def intento(trial):
        hp = {'num_leaves': trial.suggest_int('num_leaves', 4, 64, log=True),
              'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.1, log=True),
              'min_data_in_leaf': trial.suggest_int('min_data_in_leaf', 10, 300, log=True),
              'feature_fraction': trial.suggest_float('feature_fraction', 0.1, 0.8),
              'bagging_fraction': trial.suggest_float('bagging_fraction', 0.5, 1.0),
              'lambda_l2': trial.suggest_float('lambda_l2', 1e-3, 10, log=True)}
        # AUC medio de los 4 pliegues para cada cantidad de árboles (100 a 1.000), elige la mejor cantidad
        cortes = list(range(100, 1001, 100))
        aucs = {k: [] for k in cortes}
        for dtr, Xva, yva in pliegues:
            mo = lgb.train(params_bajas(hp, 100), dtr, num_boost_round=max(cortes))
            for k in cortes:
                aucs[k].append(roc_auc_score(yva, mo.predict(Xva, num_iteration=k)))
        media = {k: float(np.mean(v)) for k, v in aucs.items()}
        k = max(media, key=media.get)
        trial.set_user_attr('arboles', k)
        trial.set_user_attr('auc_por_pliegue', aucs[k])
        print(f'intento {trial.number}: {hp} -> {k} árboles, AUC {media[k]:.4f}', flush=True)
        return media[k]

    est = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=12345))
    est.enqueue_trial({k: v for k, v in RECETA_IT30.items() if k != 'arboles'} | {'lambda_l2': 1e-3})
    est.optimize(intento, n_trials=N_INTENTOS)
    est.trials_dataframe().to_csv(AQUI / 'etapa1_intentos.csv', index=False)
    b = est.best_trial
    lgbm = {**b.params, 'arboles': b.user_attrs['arboles'], 'auc': b.value,
            'auc_por_pliegue': b.user_attrs['auc_por_pliegue'], 'auc_receta_it30': est.trials[0].value}
    rf = buscar_rf(pliegues_df)
    # Ganador fijado de antemano: mayor AUC medio; si la diferencia es < EMPATE_AUC, LightGBM (es el del 73).
    ganador = 'rf' if rf['auc'] - lgbm['auc'] >= EMPATE_AUC else 'lgbm'
    mejor_auc = rf['auc'] if ganador == 'rf' else lgbm['auc']
    res = {'lgbm': lgbm, 'rf': rf, 'ganador': ganador, 'auc_ganador': mejor_auc, 'sigue': mejor_auc >= AUC_MINIMO}
    (AQUI / 'etapa1.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


def combinar(p, q, a):
    """log del puntaje: log P(baja) + a log P(BAJA+2 | baja). Ordena igual que el producto."""
    return np.log(np.clip(p, 1e-12, 1)) + a * np.log(np.clip(q, 1e-12, 1))


def etapa1b():
    e1 = json.loads((AQUI / 'etapa1.json').read_text(encoding='utf-8'))
    if not e1['sigue']:
        raise SystemExit('La etapa 1 no llegó al AUC mínimo: no se sigue.')
    clases = ri.clases_2019()
    datos = leer([201903, 201904, 201906], clases)
    # 73 con train 201903-04 (5 semillas), predice 201906
    X73 = pd.concat([datos[m][0] for m in (201903, 201904)])
    cl73 = pd.concat([datos[m][1] for m in (201903, 201904)]).to_numpy()
    d73 = lgb.Dataset(X73.to_numpy(np.float32), label=np.isin(cl73, ['BAJA+1', 'BAJA+2']).astype('int8'),
                      weight=np.where(cl73 == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0).astype(np.float32),
                      feature_name=list(X73.columns), params=DSP).construct()
    X6, cl6 = datos[201906]
    p = np.mean([lgb.train(rp.mod.parametros_lgb(rp.HP, s), d73, num_boost_round=rp.ARBOLES)
                 .predict(X6[list(X73.columns)].to_numpy(np.float32)) for s in range(100, 105)], axis=0)
    Xb, yb = solo_bajas(datos, [201903, 201904])
    q = np.mean([ajustar(Xb, yb, e1, s)(X6) for s in range(100, 105)], axis=0)
    c = cl6.rename('clase_ternaria').reset_index()
    res = {}
    for a in EXPONENTES:
        r = ev.evaluar(pd.DataFrame({'numero_de_cliente': X6.index, 'prob': combinar(p, q, a)}), c)
        res[str(a)] = r['ganancia_meseta']
        print(f'a = {a}: {r["ganancia_meseta"] / 1e6:.2f} M', flush=True)
    a_mejor = max(EXPONENTES, key=lambda a: res[str(a)])
    salida = {'ganancia_201906': res, 'a': a_mejor, 'sigue': a_mejor > 0}
    (AQUI / 'etapa1b.json').write_text(json.dumps(salida, indent=1), encoding='utf-8')
    print(json.dumps(salida, indent=1), flush=True)


def gan_corte(pr, clase):
    d = clase.merge(pr, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def etapa2():
    e1 = json.loads((AQUI / 'etapa1.json').read_text(encoding='utf-8'))
    e1b = json.loads((AQUI / 'etapa1b.json').read_text(encoding='utf-8'))
    if not e1b['sigue']:
        raise SystemExit('En 201906 el mejor exponente es 0 (el 73 solo): no se sigue.')
    a = e1b['a']
    clases = ri.clases_2019()
    fila = {'a': a}
    for nombre, (train, meses) in VENTANAS.items():
        t = time.perf_counter()
        datos = leer(train + meses, clases)
        Xb, yb = solo_bajas(datos, train)
        q = {m: 0 for m in meses}
        for s in SEMILLAS:
            f = ajustar(Xb, yb, e1, s)
            for m in meses:
                q[m] = q[m] + f(datos[m][0]) / len(SEMILLAS)
        for m in meses:
            ids = pd.read_csv(REF_73 / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
            p = np.load(REF_73 / f'semillas_{m}.npy').mean(axis=0)
            qm = pd.Series(q[m], index=datos[m][0].index).reindex(ids).to_numpy()
            pn = pd.DataFrame({'numero_de_cliente': ids, 'prob': combinar(p, qm, a)})
            pv = pd.DataFrame({'numero_de_cliente': ids, 'prob': p})
            (SALIDA).mkdir(parents=True, exist_ok=True)
            pn.to_csv(SALIDA / f'puntaje_{m}.csv', index=False)
            c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
            en, evv = ev.evaluar(pn, c), ev.evaluar(pv, c)
            fila[f'delta_{m}'] = en['ganancia_meseta'] - evv['ganancia_meseta']
            fila[f'delta_3900_{m}'] = gan_corte(pn, c) - gan_corte(pv, c)
            fila[f'delta_top5k_{m}'] = top_bajas(pn, c) - top_bajas(pv, c)
            cb = c[c.clase_ternaria.isin(['BAJA+1', 'BAJA+2'])].merge(
                pd.DataFrame({'numero_de_cliente': ids, 'q': qm}), on='numero_de_cliente')
            fila[f'auc_bajas_{m}'] = float(roc_auc_score(cb.clase_ternaria == 'BAJA+2', cb.q))
        print(f'{nombre}: {time.perf_counter() - t:.0f} s', flush=True)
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
    (AQUI / 'etapa2.json').write_text(json.dumps(fila, indent=1), encoding='utf-8')
    print(json.dumps(fila, indent=1), flush=True)


if __name__ == '__main__':
    x = argparse.ArgumentParser()
    x.add_argument('etapa', choices=['etapa1', 'etapa1b', 'etapa2'])
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    {'etapa1': etapa1, 'etapa1b': etapa1b, 'etapa2': etapa2}[x.parse_args().etapa]()
