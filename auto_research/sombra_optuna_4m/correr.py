"""Optuna con 4 meses para la SOMBRA (pedido de KSZ, 09/12/2026, "por las dudas"). Aparte: no toca el pipeline
ni la sombra vigente, y no se anota en HISTORIAL (pedido explícito de KSZ). Plan corto en plan.md.

La sombra = baseline (iteración 0, baseline_ksz.py) + R1 + montos ÷ mediana del mes, peso 1, US r = 0,1,
con los hiperparámetros del baseline (hiperparametros_base.json: 24 hojas, lr 0,014, 505 árboles), que se
buscaron con otra ventana y nunca con 4 meses. Este script repite EXACTAMENTE la metodología del modelo 4m
(optuna_4meses/correr.py), cambiando solo la receta: 'vigente' -> 'sombra'.

Pasos (cada uno guarda lo suyo y se retoma si se corta):
  0. control  : la sombra vigente corrida con ESTE script (semilla 100) = la semilla 100 guardada en
                C:/Users/keila/datos/tanda_seis/sombra (diferencia <= 1e-9). Si no, se frena.
  1. buscar   : train 201901-04 -> valida 201906, 50 intentos, TPE semilla 12345, LightGBM semilla 17,
                hasta 3000 árboles con early stopping 100 por AUC de BAJA+2, objetivo = ganancia meseta en 201906.
  2. remedir  : los 5 mejores con 5 semillas (100-104) en 201906; se elige el mejor promedio.
  3. juez     : el elegido con 10 semillas en jul/ago/sep 2019 contra la sombra vigente guardada (informa,
                no decide nada: KSZ no piensa cambiar la sombra).

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/sombra_optuna_4m/correr.py
"""
import importlib.util
import json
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


oc = cargar('optuna_4meses', RAIZ / 'optuna_4meses' / 'correr.py')   # misma metodología: espacio, informe
ts, rp, ri, ev = oc.ts, oc.rp, oc.ri, oc.ev
BASE, HP_BASE = ts.BASE, ts.HP_BASE              # sombra: variables y parametros_lgb del baseline, sus HP
RECETA = 'sombra'                                # ts.leer_ventana: baseline + R1 + montos ÷ mediana, peso 1

TRAIN_INT, VALID_INT = oc.TRAIN_INT, oc.VALID_INT   # 201901-04 -> 201906 (igual que el 4m)
ESPACIO, INTENTOS, TOP, SEMILLAS_REMEDIR = oc.ESPACIO, oc.INTENTOS, oc.TOP, oc.SEMILLAS_REMEDIR
DSP = oc.DSP
SALIDA = Path('C:/Users/keila/datos/sombra_optuna_4m')   # predicciones (fuera de OneDrive, no van a git)


def datos_busqueda(clases, rotas):
    X, y, w, nombres, X_m = ts.leer_ventana(RECETA, TRAIN_INT, [VALID_INT], clases, rotas)
    dtrain = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=DSP, free_raw_data=True).construct()
    del X
    ids_va, X_va = X_m[VALID_INT]
    clase_va = clases[clases.foto_mes == VALID_INT][['numero_de_cliente', 'clase_ternaria']]
    y_va = (clase_va.set_index('numero_de_cliente')['clase_ternaria'].reindex(ids_va) == 'BAJA+2').astype('int8')
    dvalid = lgb.Dataset(X_va, label=y_va.to_numpy(), reference=dtrain, params=DSP).construct()
    print(f'datos de búsqueda: {len(nombres)} variables', flush=True)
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
        modelo = lgb.train(BASE.parametros_lgb(hp, 17), dtrain, num_boost_round=3000,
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


def remedir(trials, dtrain, ids_va, X_va, clase_va):
    ruta = AQUI / 'remedicion.csv'
    if ruta.exists():
        print('remedir: ya estaba', flush=True)
        return pd.read_csv(ruta)
    filas = []
    for _, f in trials.sort_values('value', ascending=False).head(TOP).iterrows():
        hp, arboles = oc.hp_de(f), int(f['user_attrs_best_iteration'])
        t = time.perf_counter()
        prob = np.zeros(len(ids_va))
        for s in SEMILLAS_REMEDIR:
            prob += lgb.train(BASE.parametros_lgb(hp, s), dtrain, num_boost_round=arboles).predict(X_va)
        prob /= len(SEMILLAS_REMEDIR)
        res = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids_va, 'prob': prob}), clase_va)
        filas.append({'intento': int(f['number']), **hp, 'arboles': arboles,
                      'meseta_1semilla': f['value'], 'meseta_5semillas': res['ganancia_meseta'],
                      'auc_5semillas': res['auc'], 'segundos': round(time.perf_counter() - t, 1)})
        print('remedir:', filas[-1], flush=True)
    df = pd.DataFrame(filas)
    df.to_csv(ruta, index=False)
    return df


def entrenar_juez(hp, arboles, clases, rotas, salida, semillas=None):
    """Como oc.entrenar_juez pero con la receta de la sombra (julio: 201902-05; ago/sep: 201903-06)."""
    semillas = ts.SEMILLAS if semillas is None else semillas
    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((salida / f'semillas_{m}.npy').exists() for m in meses):
            continue
        t = time.perf_counter()
        X, y, w, nombres, X_m = ts.leer_ventana(RECETA, train, meses, clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=DSP, free_raw_data=True).construct()
        del X
        por = {m: [] for m in X_m}
        for s in semillas:
            p = BASE.parametros_lgb(hp, s)
            assert p['objective'] == 'binary'        # si no, el undersampling por árbol no actúa
            mo = lgb.train(p, ds, num_boost_round=arboles)
            for m, (ids, Xp) in X_m.items():
                por[m].append(mo.predict(Xp))
        salida.mkdir(parents=True, exist_ok=True)
        for m, (ids, Xp) in X_m.items():
            np.save(salida / f'semillas_{m}.npy', np.array(por[m]))
            pd.Series(ids).to_csv(salida / f'clientes_{m}.csv', index=False)
        print(f'juez {ventana} ({salida.name}): {time.perf_counter() - t:.0f} s', flush=True)


def control_sombra(clases, rotas):
    """La sombra vigente corrida con este script (semilla 100) tiene que reproducir la guardada."""
    carpeta = SALIDA / 'control_sombra_s100'
    entrenar_juez(HP_BASE, int(HP_BASE['num_arboles']), clases, rotas, carpeta, semillas=[100])
    dif = 0.0
    for m in ts.MESES:
        ids_c, c = oc.leer_semillas(carpeta, m)
        ids_g, g = oc.leer_semillas(ts.SALIDA / 'sombra', m)
        assert (ids_c == ids_g).all(), f'{m}: clientes distintos'
        dif = max(dif, float(np.abs(c[0] - g[0]).max()))
    print(f'CONTROL sombra semilla 100: diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('El control no reproduce la sombra guardada: se frena.')


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    control_sombra(clases, rotas)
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
    print('Elegido (sombra 4m):', elegido, flush=True)
    entrenar_juez(hp, arboles, clases, rotas, SALIDA / 'sombra_4m')
    fila = oc.informe('sombra 4m: Optuna 4 meses (201901-04 -> 201906)', SALIDA / 'sombra_4m',
                      ts.SALIDA / 'sombra', clases)
    actual = {k: HP_BASE[k] for k in ESPACIO}
    fila['hp_sombra_4m'] = elegido
    fila['hp_sombra_actual'] = {**actual, 'arboles': int(HP_BASE['num_arboles']),
                                'lr_x_arboles': round(actual['learning_rate'] * int(HP_BASE['num_arboles']), 2)}
    (AQUI / 'resultado.json').write_text(json.dumps(fila, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    print(json.dumps(fila, indent=1, ensure_ascii=False, default=float), flush=True)


if __name__ == '__main__':
    main()
