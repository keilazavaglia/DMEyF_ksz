"""Optuna con 4 meses sobre el 73 + R1 (plan y regla en plan.md, fijados antes de correr).

Tres pasos, cada uno guarda lo suyo y se retoma si se corta:
  1. buscar   : copia de iteraciones/007/optimizar.py con train 201901-04 -> valida 201906 y la receta 73 + R1.
                50 intentos, 1 semilla (17), early stopping por AUC, objetivo = ganancia meseta en 201906.
  2. remedir  : los 5 mejores intentos con 5 semillas (100-104) en 201906; se elige el mejor promedio.
  3. juez     : el elegido con 10 semillas (100-109) en julio, agosto y septiembre 2019, contra el vigente
                guardado en C:/Users/keila/datos/tanda_seis/vigente, con la regla de tanda_seis.juzgar.

Ejemplo de la búsqueda: un intento propone 200 hojas, lr 0,02, min_data 40...; se entrena con 201901-04
(hasta 3000 árboles, corta si el AUC de 201906 no mejora en 100), y vale la ganancia meseta de 201906.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/optuna_4meses/correr.py
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import optuna
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ts = cargar('tanda_seis', RAIZ / 'tanda_seis' / 'correr.py')   # receta vigente (leer_ventana) y juez
rp, ri, ev = ts.rp, ts.ri, ts.ev                               # reparar (73, HP, R1), clases_2019, evaluar

TRAIN_INT, VALID_INT = [201901, 201902, 201903, 201904], 201906
ESPACIO = {                                                    # igual que iteraciones/007/optimizar.py
    'num_leaves': (8, 256, 'int', True),
    'learning_rate': (0.01, 0.3, 'float', True),
    'min_data_in_leaf': (20, 5000, 'int', True),
    'feature_fraction': (0.1, 1.0, 'float', False),
    'bagging_fraction': (0.2, 1.0, 'float', False),
}
INTENTOS, TOP, SEMILLAS_REMEDIR = 50, 5, list(range(100, 105))
SALIDA = Path('C:/Users/keila/datos/optuna_4meses')           # predicciones del juez (fuera de OneDrive)
DSP = {'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}


def datos_busqueda(clases, rotas):
    X, y, w, nombres, X_m = ts.leer_ventana('vigente', TRAIN_INT, [VALID_INT], clases, rotas)
    dtrain = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=DSP, free_raw_data=True).construct()
    del X
    ids_va, X_va = X_m[VALID_INT]
    clase_va = clases[clases.foto_mes == VALID_INT][['numero_de_cliente', 'clase_ternaria']]
    y_va = (clase_va.set_index('numero_de_cliente')['clase_ternaria'].reindex(ids_va) == 'BAJA+2').astype('int8')
    dvalid = lgb.Dataset(X_va, label=y_va.to_numpy(), reference=dtrain, params=DSP).construct()
    return dtrain, dvalid, ids_va, X_va, clase_va


def buscar(dtrain, dvalid, ids_va, X_va, clase_va):
    ruta = AQUI / 'optuna_trials.csv'
    if ruta.exists():
        print('buscar: ya estaba', flush=True)
        return pd.read_csv(ruta)
    t0 = time.perf_counter()

    def objetivo(trial):
        hp = {}
        for nombre, (lo, hi, tipo, log) in ESPACIO.items():
            hp[nombre] = (trial.suggest_int(nombre, lo, hi, log=log) if tipo == 'int'
                          else trial.suggest_float(nombre, lo, hi, log=log))
        t = time.perf_counter()
        modelo = lgb.train(rp.mod.parametros_lgb(hp, 17), dtrain, num_boost_round=3000,
                           valid_sets=[dvalid], callbacks=[lgb.early_stopping(100, verbose=False)])
        trial.set_user_attr('best_iteration', modelo.best_iteration)
        trial.set_user_attr('auc', modelo.best_score['valid_0']['auc'])
        trial.set_user_attr('segundos', round(time.perf_counter() - t, 1))
        prob = modelo.predict(X_va, num_iteration=modelo.best_iteration)
        res = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids_va, 'prob': prob}), clase_va)
        print(f'intento {trial.number}: {hp} árboles {modelo.best_iteration} -> meseta '
              f'{res["ganancia_meseta"] / 1e6:.1f} M ({time.perf_counter() - t:.0f} s)', flush=True)
        return res['ganancia_meseta']

    estudio = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=12345))
    estudio.optimize(objetivo, n_trials=INTENTOS)
    df = estudio.trials_dataframe()
    df.to_csv(ruta, index=False)
    print(f'buscar: {time.perf_counter() - t0:.0f} s', flush=True)
    return df


def hp_de(fila):
    return {k: (int(fila[f'params_{k}']) if ESPACIO[k][2] == 'int' else float(fila[f'params_{k}']))
            for k in ESPACIO}


def remedir(trials, dtrain, ids_va, X_va, clase_va):
    ruta = AQUI / 'remedicion.csv'
    if ruta.exists():
        print('remedir: ya estaba', flush=True)
        return pd.read_csv(ruta)
    mejores = trials.sort_values('value', ascending=False).head(TOP)
    filas = []
    for _, f in mejores.iterrows():
        hp, arboles = hp_de(f), int(f['user_attrs_best_iteration'])
        t = time.perf_counter()
        prob = np.zeros(len(ids_va))
        for s in SEMILLAS_REMEDIR:
            prob += lgb.train(rp.mod.parametros_lgb(hp, s), dtrain, num_boost_round=arboles).predict(X_va)
        prob /= len(SEMILLAS_REMEDIR)
        res = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids_va, 'prob': prob}), clase_va)
        filas.append({'intento': int(f['number']), **hp, 'arboles': arboles,
                      'meseta_1semilla': f['value'], 'meseta_5semillas': res['ganancia_meseta'],
                      'auc_5semillas': res['auc'], 'segundos': round(time.perf_counter() - t, 1)})
        print('remedir:', filas[-1], flush=True)
    df = pd.DataFrame(filas)
    df.to_csv(ruta, index=False)
    return df


def juez(hp, arboles, clases, rotas):
    """El elegido en las dos ventanas del juez, 10 semillas; guarda como tanda_seis (semillas_<m>.npy)."""
    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((SALIDA / f'semillas_{m}.npy').exists() for m in meses):
            continue
        t = time.perf_counter()
        X, y, w, nombres, X_m = ts.leer_ventana('vigente', train, meses, clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=DSP, free_raw_data=True).construct()
        del X
        por = {m: [] for m in X_m}
        for s in ts.SEMILLAS:
            mo = lgb.train(rp.mod.parametros_lgb(hp, s), ds, num_boost_round=arboles)
            for m, (ids, Xp) in X_m.items():
                por[m].append(mo.predict(Xp))
        SALIDA.mkdir(parents=True, exist_ok=True)
        for m, (ids, Xp) in X_m.items():
            np.save(SALIDA / f'semillas_{m}.npy', np.array(por[m]))
            pd.Series(ids).to_csv(SALIDA / f'clientes_{m}.csv', index=False)
        print(f'juez {ventana}: {time.perf_counter() - t:.0f} s', flush=True)


def pred_nuevo(m):
    arr = np.load(SALIDA / f'semillas_{m}.npy')
    ids = pd.read_csv(SALIDA / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    dtrain, dvalid, ids_va, X_va, clase_va = datos_busqueda(clases, rotas)
    trials = buscar(dtrain, dvalid, ids_va, X_va, clase_va)
    rem = remedir(trials, dtrain, ids_va, X_va, clase_va)
    del dtrain, dvalid
    el = rem.sort_values('meseta_5semillas', ascending=False).iloc[0]
    hp = {k: (int(el[k]) if ESPACIO[k][2] == 'int' else float(el[k])) for k in ESPACIO}
    arboles = int(el['arboles'])
    elegido = {**hp, 'arboles': arboles, 'intento': int(el['intento']),
               'lr_x_arboles': round(hp['learning_rate'] * arboles, 2)}
    (AQUI / 'hiperparametros.json').write_text(json.dumps(elegido, indent=2))
    print('Elegido:', elegido, flush=True)
    juez(hp, arboles, clases, rotas)
    fila = ts.juzgar('optuna 4 meses (201901-04 -> 201906)', pred_nuevo, clases)
    hp73 = {k: rp.HP[k] for k in ESPACIO}
    auc_sube = all(fila[f'auc_{m}'] > fila[f'auc_vigente_{m}'] for m in ts.MESES)
    fila['auc_sube_3_meses'] = auc_sube
    if fila['resultado'] in ('empate', 'descartado') and auc_sube:      # señal secundaria (plan.md)
        fila['resultado'] += ' (revisar: AUC sube en los 3 meses)'
    fila['hp_nuevo'] = elegido
    fila['hp_73'] = {**hp73, 'arboles': rp.ARBOLES, 'lr_x_arboles': round(hp73['learning_rate'] * rp.ARBOLES, 2)}
    for m in ts.MESES:                       # métricas estándar del nuevo y del vigente (descriptivas)
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        for nombre, p in (('nuevo', pred_nuevo(m)), ('vigente', ts.pred('vigente', m))):
            d = c.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
            top = d['clase_ternaria'].to_numpy()[:ts.CORTE] == 'BAJA+2'
            total = int((d['clase_ternaria'] == 'BAJA+2').sum())
            r = ev.evaluar(p, c)
            fila[f'{nombre}_{m}'] = {'ganancia_3900': ts.gan_corte(p, c), 'meseta': r['ganancia_meseta'],
                                     'pct_de_la_maxima_3900': round(ts.gan_corte(p, c) / (total * 1_072_500), 3),
                                     'auc': r['auc'], 'recall_3900': round(top.sum() / total, 3),
                                     'precision_3900': round(top.mean(), 3), 'baja2_mes': total}
    (AQUI / 'resultado.json').write_text(json.dumps(fila, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    print(json.dumps(fila, indent=1, ensure_ascii=False, default=float), flush=True)


if __name__ == '__main__':
    main()
