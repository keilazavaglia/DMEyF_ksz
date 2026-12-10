"""LightGBM con undersampling por árbol, entrenamiento por semillas y caché de modelos.

Undersampling por árbol (r): cada árbol usa bagging_fraction de los positivos y bagging_fraction x r de los
CONTINUA, sorteados de nuevo en cada árbol (pos_bagging_fraction / neg_bagging_fraction de LightGBM).

Cambios nuestros (10/12/2026): parámetros iguales a pipeline_0 / auto-research, peso de BAJA+2 en el Dataset y en
la clave del modelo, semillas fijas 100, 101, ... (las elige strategies/core.py).

Caché: un modelo queda definido por (receta, meses de entrenamiento, hiperparámetros, peso, semilla). Si ya está
guardado en store/modelos/, se lee en vez de entrenarlo de nuevo.
"""
import hashlib
import json
import time

import lightgbm as lgb
import numpy as np

from storage import commit, tmp_path, write_text_atomic


def params(hp: dict, seed: int, threads: int, r: float) -> dict:
    """Los MISMOS parámetros del auto-research y de pipeline_0 (cambio nuestro): así el pipeline reproduce lo medido.
    threads = 0: no se fija num_threads (LightGBM usa todos los núcleos), igual que pipeline_0."""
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


def dataset(X, y, names, threads=0, reference=None, weight=None) -> lgb.Dataset:
    """weight (cambio nuestro): peso de cada fila (2 para BAJA+2 en S1 y S2). Mismos parámetros que pipeline_0."""
    ds_params = {'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}
    return lgb.Dataset(X, label=y, weight=weight, feature_name=names, params=ds_params, reference=reference,
                       free_raw_data=True).construct()


def seeds(master_seed: int, stream: str, n: int) -> list[int]:
    """n semillas derivadas del número maestro y del nombre de uso ('busqueda', 'produccion', ...)."""
    key = int(hashlib.sha256(stream.encode()).hexdigest()[:8], 16)
    ss = np.random.SeedSequence([master_seed, key])
    return [int(x % (2**31 - 1)) for x in ss.generate_state(n)]


def model_key(recipe: str, months: list[int], hp: dict, num_rounds: int, r: float, weight_baja2: float = 1.0) -> str:
    spec = {'recipe': recipe, 'months': months, 'hp': hp, 'rounds': num_rounds, 'r': r}
    if weight_baja2 != 1.0:
        spec['w'] = weight_baja2       # (nuestro) el peso de BAJA+2 también distingue el modelo
    return f'{months[0]}_{months[-1]}_{hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:10]}'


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


def importance(boosters, names) -> dict:
    gain = np.mean([b.feature_importance(importance_type='gain') for b in boosters], axis=0)
    return dict(zip(names, gain.tolist()))
