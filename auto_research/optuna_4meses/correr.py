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


def entrenar_juez(hp, arboles, clases, rotas, salida, semillas=None):
    """Un modelo por ventana del juez (julio: 201902-05; agosto y septiembre: 201903-06), receta 73 + R1,
    con los hiperparámetros dados. Guarda una predicción por semilla (semillas_<m>.npy), como tanda_seis."""
    semillas = ts.SEMILLAS if semillas is None else semillas
    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((salida / f'semillas_{m}.npy').exists() for m in meses):
            continue
        t = time.perf_counter()
        X, y, w, nombres, X_m = ts.leer_ventana('vigente', train, meses, clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=DSP, free_raw_data=True).construct()
        del X
        por = {m: [] for m in X_m}
        for s in semillas:
            p = rp.mod.parametros_lgb(hp, s)
            assert p['objective'] == 'binary'        # cross_entropy/lambdarank apagarían pos/neg_bagging
            mo = lgb.train(p, ds, num_boost_round=arboles)
            for m, (ids, Xp) in X_m.items():
                por[m].append(mo.predict(Xp))
        salida.mkdir(parents=True, exist_ok=True)
        for m, (ids, Xp) in X_m.items():
            np.save(salida / f'semillas_{m}.npy', np.array(por[m]))
            pd.Series(ids).to_csv(salida / f'clientes_{m}.csv', index=False)
        print(f'juez {ventana} ({salida.name}): {time.perf_counter() - t:.0f} s', flush=True)


def leer_semillas(carpeta, m):
    arr = np.load(carpeta / f'semillas_{m}.npy')
    ids = pd.read_csv(carpeta / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return ids, arr


def pred_de(carpeta):
    def f(m):
        ids, arr = leer_semillas(carpeta, m)
        return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})
    return f


def control_vigente(clases, rotas):
    """Control de reproducción: el 73 + R1 corrido con ESTE script (semilla 100) tiene que dar lo mismo que la
    semilla 100 guardada del vigente de tanda_seis. Si no, se frena (la comparación no sería pareada)."""
    carpeta = SALIDA / 'control_vigente_s100'
    entrenar_juez(rp.HP, rp.ARBOLES, clases, rotas, carpeta, semillas=[100])
    dif = 0.0
    for m in ts.MESES:
        ids_c, c = leer_semillas(carpeta, m)
        ids_g, g = leer_semillas(ts.SALIDA / 'vigente', m)
        assert (ids_c == ids_g).all(), f'{m}: clientes distintos'
        dif = max(dif, float(np.abs(c[0] - g[0]).max()))
    print(f'CONTROL vigente semilla 100: diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('El control no reproduce el vigente guardado: se frena.')
    return dif


def auc_de(clase, ids, prob):
    return ev.evaluar(pd.DataFrame({'numero_de_cliente': ids, 'prob': prob}), clase)['auc']


def juzgar_contra(nombre, pn, pr, clases, meses):
    """Misma lógica que tanda_seis.juzgar (regla vigente), pero contra la referencia pr (no siempre el 73) y
    con los meses dados. Con la referencia = vigente y los 3 meses, da exactamente lo mismo que ts.juzgar."""
    fila = {'prueba': nombre, 'meses_juez': list(meses)}
    for m in meses:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        a, b = pn(m), pr(m)
        en, er = ev.evaluar(a, c), ev.evaluar(b, c)
        fila[f'delta_{m}'] = en['ganancia_meseta'] - er['ganancia_meseta']
        fila[f'delta_3900_{m}'] = ts.gan_corte(a, c) - ts.gan_corte(b, c)
        fila[f'delta_top5k_{m}'] = ts.top_bajas(a, c) - ts.top_bajas(b, c)
        fila[f'auc_{m}'] = en['auc']
        fila[f'auc_ref_{m}'] = er['auc']
    d = [fila[f'delta_{m}'] for m in meses]
    fila['delta_media'] = float(np.mean(d))
    fila['delta_3900_media'] = float(np.mean([fila[f'delta_3900_{m}'] for m in meses]))
    fila['delta_top5k_media'] = float(np.mean([fila[f'delta_top5k_{m}'] for m in meses]))
    if all(x > 0 for x in d) and fila['delta_media'] >= ts.MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'mantenido'
    elif abs(fila['delta_media']) < ts.MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'empate'
    else:
        fila['resultado'] = 'descartado'
    return fila


def informe(nombre, carpeta_n, carpeta_r, clases, meses=None):
    """Decisión con la regla vigente (ts.juzgar, por ganancia meseta) + métricas que no deciden:
    Δ a 3.900, Δ ganancia máxima de la curva, % de la máxima, recall/precisión a 3.900, BAJA+2 del mes,
    AUC de cada lado y Δ AUC pareado por semilla (media y desvío entre semillas).
    DUDOSO (pedido de KSZ, fijado antes de ver números): no es 'mantenido' pero en todos los meses del juez
    Δ AUC (promedio de semillas) > 2 × desvío entre semillas del Δ AUC pareado."""
    meses = tuple(ts.MESES if meses is None else meses)
    pn, pr = pred_de(carpeta_n), pred_de(carpeta_r)
    fila = juzgar_contra(nombre, pn, pr, clases, meses)
    juez_ref = {}
    sube = []
    for m in meses:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        total = int((c['clase_ternaria'] == 'BAJA+2').sum())
        lado = {}
        for etiqueta, p in (('nuevo', pn(m)), ('ref', pr(m))):
            d = c.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
            top = d['clase_ternaria'].to_numpy()[:ts.CORTE] == 'BAJA+2'
            r = ev.evaluar(p, c)
            g = ts.gan_corte(p, c)
            lado[etiqueta] = {'ganancia_3900': g, 'meseta': r['ganancia_meseta'], 'ganancia_max': r['ganancia_max'],
                              'pct_de_la_maxima_3900': round(g / (total * 1_072_500), 3), 'auc': r['auc'],
                              'recall_3900': round(top.sum() / total, 3), 'precision_3900': round(top.mean(), 3)}
        ids_n, a_n = leer_semillas(carpeta_n, m)
        ids_r, a_r = leer_semillas(carpeta_r, m)
        assert (ids_n == ids_r).all()
        d_auc = np.array([auc_de(c, ids_n, a_n[i]) - auc_de(c, ids_r, a_r[i]) for i in range(len(a_n))])
        delta_auc = lado['nuevo']['auc'] - lado['ref']['auc']
        de = float(d_auc.std(ddof=1))
        sube.append(delta_auc > 2 * de)
        juez_ref[m] = {'baja2_mes': total, **{f'{k}_{e}': v for e in lado for k, v in lado[e].items()},
                       'delta_ganancia_max': lado['nuevo']['ganancia_max'] - lado['ref']['ganancia_max'],
                       'delta_auc': round(delta_auc, 5), 'delta_auc_por_semilla_media': round(float(d_auc.mean()), 5),
                       'delta_auc_desvio_semillas': round(de, 5)}
    fila['metricas'] = juez_ref
    fila['delta_auc_media'] = round(float(np.mean([juez_ref[m]['delta_auc'] for m in meses])), 5)
    fila['delta_ganancia_max_media'] = float(np.mean([juez_ref[m]['delta_ganancia_max'] for m in meses]))
    if fila['resultado'] != 'mantenido' and all(sube):
        fila['resultado'] += ' — DUDOSO, revisar con KSZ (AUC sube > 2 desvíos en todos los meses del juez)'
    return fila


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    control_vigente(clases, rotas)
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
    print('Elegido (modelo 4m):', elegido, flush=True)
    entrenar_juez(hp, arboles, clases, rotas, SALIDA / 'modelo_4m')
    fila = informe('modelo 4m: Optuna 4 meses (201901-04 -> 201906)', SALIDA / 'modelo_4m',
                   ts.SALIDA / 'vigente', clases)
    hp73 = {k: rp.HP[k] for k in ESPACIO}
    fila['hp_modelo_4m'] = elegido
    fila['hp_73'] = {**hp73, 'arboles': rp.ARBOLES, 'lr_x_arboles': round(hp73['learning_rate'] * rp.ARBOLES, 2)}
    (AQUI / 'resultado.json').write_text(json.dumps(fila, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    print(json.dumps(fila, indent=1, ensure_ascii=False, default=float), flush=True)


if __name__ == '__main__':
    main()
