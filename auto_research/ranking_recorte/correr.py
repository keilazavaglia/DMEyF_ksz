"""Recorte previo de CONTINUA (puchos del 10 %, todas las bajas): binary, ranking y Random Forest contra el 73
(plan.md de esta carpeta).

Puchos: en cada mes de train, las CONTINUA se reparten al azar (permutación fija, semilla 2026) en 10 puchos
disjuntos del 10 %. La semilla 100 + k usa el pucho k (más todas las bajas). Filtro: semillas 100-104 = puchos 0-4
(la mitad de las CONTINUA). Confirmación: semillas 105-109 = puchos 5-9, que el filtro no vio.

Variantes, sobre la MISMA muestra por semilla:
  R1 binary  : LightGBM con los hiperparámetros del 73, BAJA+1 y BAJA+2 = 1, peso BAJA+2 = 2, bagging común 0,732
               por árbol (en cada árbol entra el 73,2 % de las bajas y el 7,32 % de las CONTINUA originales, igual
               proporción que el 73). Aísla: pucho fijo por semilla contra sorteo nuevo de CONTINUA en cada árbol.
  R2 ranking : lo mismo con objective lambdarank, relevancia CONTINUA 0, BAJA+1 1, BAJA+2 2 (ganancias 0, 1, 3),
               grupos = meses. Contra R1 aísla ranking contra binary sobre los mismos datos.
  R3 RF      : Random Forest (500 árboles) con las k variables (k elegido en la validación interna) de mayor importancia de un LightGBM R1 (semilla 100)
               de la misma ventana; hiperparámetros elegidos antes con validación interna (201903-04 -> 201906).
Julio (train 201902-05), agosto y septiembre (train 201903-06). Octubre (201910) no se predice.

Uso (desde py):
  .venv/Scripts/python.exe -u auto_research/ranking_recorte/correr.py filtro
  .venv/Scripts/python.exe -u auto_research/ranking_recorte/correr.py confirmar --solo R1   (solo lo que pase)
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

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ.parent / 'exploratorio_2020' / 'rotas_reparar'))
import reparar as rp                                           # noqa: E402
import rotura_inducida as ri                                   # noqa: E402

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402

lgb = rp.lgb
REF_73 = Path('C:/Users/keila/datos/bagging_bajas/73')        # 73 con semillas 100-109 (fila k = semilla 100 + k)
SALIDA = Path('C:/Users/keila/datos/ranking_recorte')
VENTANAS = {'ago_sep': ([201903, 201904, 201905, 201906], [201908, 201909]),
            'julio': ([201902, 201903, 201904, 201905], [201907])}
SEMILLAS = {'filtro': list(range(100, 105)), 'confirmar': list(range(105, 110))}
N_PUCHOS = 10
SEMILLA_PUCHOS = 2026
TRUNCAMIENTO = 1300          # posiciones de arriba que cuidan las parejas de lambdarank (zona de contacto, ver plan)
TOPE_MINUTOS_MODELO = 10     # si UN modelo de ranking tarda más, se frena (ver plan)
K_RF_OPCIONES = [20, 40, 60, 100, 200]   # cuántas variables usa el RF: lo elige la validación interna
N_INTENTOS_RF = 20
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900
DSP = {'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}


def leer(train, meses, clases):
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    X_tr, cl_tr = {}, {}
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = rp.mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any()
        X_tr[x], cl_tr[x] = X.to_numpy(np.float32), cl.to_numpy()
        nombres = list(X.columns)
    X_m = {}
    for m in meses:
        X = rp.mod.armar_variables(meses_df, m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr, cl_tr, nombres, X_m


def muestra(X_tr, cl_tr, semilla):
    """Todas las bajas + el pucho (semilla - 100) de las CONTINUA de cada mes. Filas ordenadas por mes."""
    k = semilla - 100
    Xs, cls, grupos = [], [], []
    for x in sorted(X_tr):
        cl = cl_tr[x]
        cont = np.flatnonzero(cl == 'CONTINUA')
        perm = np.random.default_rng(SEMILLA_PUCHOS + x).permutation(cont)   # fija por mes: puchos disjuntos
        pucho = np.array_split(perm, N_PUCHOS)[k]
        elegidas = np.sort(np.concatenate([np.flatnonzero(cl != 'CONTINUA'), pucho]))
        Xs.append(X_tr[x][elegidas])
        cls.append(cl[elegidas])
        grupos.append(len(elegidas))
    return np.concatenate(Xs), np.concatenate(cls), grupos


def params(variante, semilla):
    p = rp.mod.parametros_lgb(rp.HP, semilla)
    del p['pos_bagging_fraction'], p['neg_bagging_fraction']
    p['bagging_fraction'] = rp.HP['bagging_fraction']          # 0,732 común, por árbol
    p['bagging_freq'] = 1
    if variante == 'R2':
        p.update({'objective': 'lambdarank', 'metric': 'ndcg', 'label_gain': [0, 1, 3],
                  'lambdarank_truncation_level': TRUNCAMIENTO})
    return p


def dataset_binario(X, cl, nombres):
    return lgb.Dataset(X, label=(cl != 'CONTINUA').astype('int8'),
                       weight=np.where(cl == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0).astype(np.float32),
                       feature_name=nombres, params=DSP)


def seleccionar(X, cl, nombres):
    """Ranking de variables para el RF: importancia (gain) de un LightGBM R1 (semilla 100) entrenado con la muestra
    de la MISMA ventana de train. No mira los meses a predecir."""
    mo = lgb.train(params('R1', 100), dataset_binario(X, cl, nombres), num_boost_round=rp.ARBOLES)
    imp = pd.Series(mo.feature_importance('gain'), index=nombres).sort_values(ascending=False)
    return list(imp.index)                                  # ordenadas; el RF usa las primeras k


def entrenar_rf(X, cl, hp, semilla):
    # Nulos: quedan como nulos (scikit-learn >= 1.4 los manda en cada corte al lado que más gana). BAJA+2 pesa 2.
    rf = RandomForestClassifier(n_estimators=500, max_features=hp['max_features'],
                                min_samples_leaf=hp['min_samples_leaf'], max_samples=hp['max_samples'],
                                max_depth=hp['max_depth'], n_jobs=-1, random_state=semilla)
    return rf.fit(X, (cl != 'CONTINUA').astype('int8'), sample_weight=np.where(cl == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0))


def rf_hiperparametros(clases):
    """Validación interna (no mira julio-septiembre): pucho 0 de 201903-04, valida 201906 completo por ganancia
    meseta. Optuna 20 intentos, TPE semilla fija. Referencia: LightGBM R1 con el mismo criterio."""
    X_tr, cl_tr, nombres, X_m = leer([201903, 201904], [201906], clases)
    X, cl, _ = muestra(X_tr, cl_tr, 100)
    orden = [nombres.index(c) for c in seleccionar(X, cl, nombres)]
    ids, X6 = X_m[201906]
    c6 = clases[clases.foto_mes == 201906][['numero_de_cliente', 'clase_ternaria']]
    gan = lambda p: ev.evaluar(pd.DataFrame({'numero_de_cliente': ids, 'prob': p}), c6)['ganancia_meseta']  # noqa

    def intento(trial):
        hp = {'k': trial.suggest_categorical('k', K_RF_OPCIONES),
              'max_features': trial.suggest_float('max_features', 0.05, 0.5),
              'min_samples_leaf': trial.suggest_int('min_samples_leaf', 5, 500, log=True),
              'max_samples': trial.suggest_float('max_samples', 0.3, 1.0),
              'max_depth': trial.suggest_categorical('max_depth', [None, 10, 20])}
        t = time.perf_counter()
        idx = orden[:hp['k']]
        g = gan(entrenar_rf(X[:, idx], cl, hp, 100).predict_proba(X6[:, idx])[:, 1])
        print(f'RF intento {trial.number}: {hp} -> {g / 1e6:.2f} M ({time.perf_counter() - t:.0f} s)', flush=True)
        return g

    est = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=12345))
    est.optimize(intento, n_trials=N_INTENTOS_RF)
    ref = gan(lgb.train(params('R1', 100), dataset_binario(X, cl, nombres), num_boost_round=rp.ARBOLES).predict(X6))
    res = {**est.best_trial.params, 'ganancia_201906': est.best_value, 'ganancia_201906_lgbm_R1': ref}
    (AQUI / 'rf_hiperparametros.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


class Lento(Exception):
    pass


def correr(variante, semillas, clases, ventanas=('ago_sep', 'julio')):
    for nombre in ventanas:
        train, meses = VENTANAS[nombre]
        carpeta = SALIDA / variante / nombre
        faltan = [s for s in semillas if not (carpeta / f'semilla_{s}.npz').exists()]
        if not faltan:
            continue
        X_tr, cl_tr, nombres, X_m = leer(train, meses, clases)
        carpeta.mkdir(parents=True, exist_ok=True)
        if variante == 'R3':
            hp_rf = json.loads((AQUI / 'rf_hiperparametros.json').read_text(encoding='utf-8'))
            cols = seleccionar(*muestra(X_tr, cl_tr, 100)[:2], nombres)[:hp_rf['k']]
            (carpeta / 'variables.json').write_text(json.dumps(cols), encoding='utf-8')
            idx = [nombres.index(c) for c in cols]
        for s in faltan:
            t = time.perf_counter()
            X, cl, grupos = muestra(X_tr, cl_tr, s)
            if variante == 'R3':
                rf = entrenar_rf(X[:, idx], cl, hp_rf, s)
                pr = {m: rf.predict_proba(Xp[:, idx])[:, 1] for m, (ids, Xp) in X_m.items()}
            else:
                if variante == 'R1':
                    d = dataset_binario(X, cl, nombres)
                else:
                    d = lgb.Dataset(X, label=np.select([cl == 'BAJA+2', cl == 'BAJA+1'], [2, 1], 0).astype('int8'),
                                    group=grupos, feature_name=nombres, params=DSP)
                mo = lgb.train(params(variante, s), d, num_boost_round=rp.ARBOLES)
                pr = {m: mo.predict(Xp) for m, (ids, Xp) in X_m.items()}
            np.savez(carpeta / f'semilla_{s}.npz', **{str(m): v for m, v in pr.items()},
                     **{f'ids_{m}': ids for m, (ids, Xp) in X_m.items()})
            seg = time.perf_counter() - t
            print(f'{variante} {nombre} semilla {s}: {seg:.0f} s', flush=True)
            if variante == 'R2' and seg > TOPE_MINUTOS_MODELO * 60:
                raise Lento(f'Un modelo de ranking tardó {seg / 60:.1f} min (> {TOPE_MINUTOS_MODELO}): se frena R2.')


def pred(variante, m, semillas):
    if variante == '73':
        arr = np.load(REF_73 / f'semillas_{m}.npy')[[s - 100 for s in semillas]]
        ids = pd.read_csv(REF_73 / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
        return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})
    nombre = 'julio' if m == 201907 else 'ago_sep'
    zs = [np.load(SALIDA / variante / nombre / f'semilla_{s}.npz') for s in semillas]
    if variante == 'R2':
        # Los puntajes de ranking no son probabilidades: se promedian los rangos (percentiles) de cada semilla.
        val = np.mean([pd.Series(z[str(m)]).rank(pct=True).to_numpy() for z in zs], axis=0)
    else:
        val = np.mean([z[str(m)] for z in zs], axis=0)
    return pd.DataFrame({'numero_de_cliente': zs[0][f'ids_{m}'], 'prob': val})


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def pierde_claro_ago_sep(v, semillas, clases):
    """Frenado temprano (plan, opción A): pierde en agosto y en septiembre y la media de los dos es <= -1,9 M."""
    d = []
    for m in (201908, 201909):
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        d.append(ev.evaluar(pred(v, m, semillas), c)['ganancia_meseta'] - ev.evaluar(pred('73', m, semillas), c)['ganancia_meseta'])
    print(f'{v} agosto/septiembre contra el 73: {[round(x / 1e6, 2) for x in d]} M', flush=True)
    return all(x < 0 for x in d) and np.mean(d) <= -MARGEN, d


def juzgar(v, ref, semillas, clases, modo, meses=MESES):
    fila = {'variante': v, 'contra': ref, 'semillas': semillas}
    for m in meses:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = pred(v, m, semillas), pred(ref, m, semillas)
        en, evv = ev.evaluar(pn, c), ev.evaluar(pv, c)
        fila[f'delta_{m}'] = en['ganancia_meseta'] - evv['ganancia_meseta']
        fila[f'delta_3900_{m}'] = gan_corte(pn, c) - gan_corte(pv, c)
        fila[f'delta_top5k_{m}'] = top_bajas(pn, c) - top_bajas(pv, c)
        fila[f'auc_{m}'] = en['auc']
        fila[f'auc_ref_{m}'] = evv['auc']
    d = [fila[f'delta_{m}'] for m in meses]
    fila['delta_media'] = float(np.mean(d))
    fila['delta_3900_media'] = float(np.mean([fila[f'delta_3900_{m}'] for m in meses]))
    fila['delta_top5k_media'] = float(np.mean([fila[f'delta_top5k_{m}'] for m in meses]))
    if modo == 'filtro':
        # Filtro (fijado en el plan): se descarta lo que pierde claro; lo demás pasa a confirmar con los otros puchos.
        claro = fila['delta_media'] <= -MARGEN or all(x < 0 for x in d)
        fila['resultado'] = 'descartado en el filtro' if claro else 'pasa a confirmar'
    elif all(x > 0 for x in d) and fila['delta_media'] >= MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'mantenido'
    elif abs(fila['delta_media']) < MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'empate'
    else:
        fila['resultado'] = 'descartado'
    return fila


def main():
    a = argparse.ArgumentParser()
    a.add_argument('modo', choices=['filtro', 'confirmar'])
    a.add_argument('--solo', nargs='+', default=['R1', 'R3', 'R2'])          # orden: R2 (incierto) al final
    a.add_argument('--sin-frenado', action='store_true', help='no frenar en agosto-septiembre')
    a.add_argument('--intentos-rf', type=int, default=10)
    a = a.parse_args()
    global N_INTENTOS_RF
    N_INTENTOS_RF = a.intentos_rf
    semillas = SEMILLAS[a.modo]
    clases = ri.clases_2019()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    if 'R3' in a.solo and not (AQUI / 'rf_hiperparametros.json').exists():
        rf_hiperparametros(clases)
    res, completas = {}, []
    for v in a.solo:                                           # de a una
        try:
            correr(v, semillas, clases, ('ago_sep',))
            if a.modo == 'filtro' and not a.sin_frenado:
                claro, d = pierde_claro_ago_sep(v, semillas, clases)
                if claro:
                    res[f'{v}_vs_73'] = {**juzgar(v, '73', semillas, clases, a.modo, (201908, 201909)),
                                         'resultado': 'descartado en agosto-septiembre (frenado temprano)'}
                    continue
            correr(v, semillas, clases, ('julio',))
        except Lento as e:
            print(e, flush=True)
            res[f'{v}_vs_73'] = {'resultado': str(e)}
            continue
        completas.append(v)
        res[f'{v}_vs_73'] = juzgar(v, '73', semillas, clases, a.modo)
        (AQUI / f'resultado_{a.modo}.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    if {'R1', 'R2'} <= set(completas):
        res['R2_vs_R1'] = {**juzgar('R2', 'R1', semillas, clases, a.modo), 'resultado': 'informativo'}
    if a.modo == 'confirmar':                                  # informativo: los 10 puchos juntos
        for v in completas:
            res[f'{v}_vs_73_10puchos'] = {**juzgar(v, '73', list(range(100, 110)), clases, 'confirmar'),
                                          'resultado': 'informativo'}
    (AQUI / f'resultado_{a.modo}.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


if __name__ == '__main__':
    main()
