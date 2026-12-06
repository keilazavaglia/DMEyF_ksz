"""LightGBM con undersampling por árbol, entrenamiento por semillas y caché de modelos.

Undersampling por árbol (r = 0,1): cada árbol usa bagging_fraction de los positivos y bagging_fraction x r de los
CONTINUA, sorteados de nuevo en cada árbol (pos_bagging_fraction / neg_bagging_fraction de LightGBM).

Los parámetros son los MISMOS del auto-research (parametros_lgb de iteraciones/073/script.py y de
baseline_ksz.py), para que el pipeline reproduzca lo que se midió. Diferencia con el código de Jaqui: el peso
de BAJA+2 (Dataset con weight) y las semillas fijas 100..109.

Caché: un modelo queda definido por (familia, meses de entrenamiento, hiperparámetros, árboles, r, peso). Si ya
está guardado en store/modelos/, se lee en vez de entrenarlo de nuevo.
"""
import hashlib
import json
import time

import lightgbm as lgb

from storage import commit, tmp_path, write_text_atomic


def params(hp: dict, seed: int, threads: int, r: float) -> dict:
    bagging = hp['bagging_fraction']
    p = {
        'objective': 'binary', 'metric': 'auc', 'verbosity': -1,
        'seed': seed, 'deterministic': True, 'force_col_wise': True,
        'num_leaves': int(hp['num_leaves']), 'learning_rate': hp['learning_rate'],
        'min_data_in_leaf': int(hp['min_data_in_leaf']), 'feature_fraction': hp['feature_fraction'],
        'bagging_freq': 1, 'pos_bagging_fraction': bagging, 'neg_bagging_fraction': bagging * r,
    }
    if threads:
        p['num_threads'] = threads
    return p


def dataset(X, y, names, weight=None) -> lgb.Dataset:
    # Mismos parámetros del Dataset que el auto-research (max_bin 255, sin pre-filtro de variables).
    ds_params = {'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}
    return lgb.Dataset(X, label=y, weight=weight, feature_name=names, params=ds_params,
                       free_raw_data=True).construct()


def model_key(family: str, months: list[int], hp: dict, num_rounds: int, r: float, weight_baja2: float) -> str:
    spec = json.dumps({'recipe': family, 'months': months, 'hp': hp, 'rounds': num_rounds, 'r': r,
                       'w': weight_baja2}, sort_keys=True)
    return f'{months[0]}_{months[-1]}_{hashlib.sha256(spec.encode()).hexdigest()[:10]}'


def train_seed(dtrain, hp, seed, threads, r, num_rounds):
    start = time.perf_counter()
    booster = lgb.train(params(hp, seed, threads, r), dtrain, num_boost_round=num_rounds)
    return booster, time.perf_counter() - start


def save_model(booster, path, meta: dict):
    tmp = tmp_path(path)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(tmp))
    commit(tmp, path)
    write_text_atomic(path.with_suffix('.json'), json.dumps(meta, indent=2))


def load_model(path):
    return lgb.Booster(model_file=str(path))
