"""Cuatro parámetros de LightGBM que nunca se miraron, cada uno por separado contra el 73 (plan.md de esta carpeta).

  ps50   : path_smooth = 50
  extra  : extra_trees = true
  bynode : feature_fraction_bynode = 0,5
  extra800: extra_trees = true con 800 árboles
  bin63  : max_bin = 63 (el dataset se arma de nuevo con 63 cortes posibles por variable)
Todo lo demás igual al 73. 10 semillas (100-109) contra el 73 con las mismas semillas (guardado en
C:/Users/keila/datos/bagging_bajas/73). Julio (train 201902-05), agosto y septiembre (train 201903-06).
Octubre (201910) no se predice.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/params_raros/validar.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ.parent / 'exploratorio_2020' / 'rotas_reparar'))
import reparar as rp                                           # noqa: E402
import rotura_inducida as ri                                   # noqa: E402

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402

SEMILLAS = list(range(100, 110))
REF_73 = Path('C:/Users/keila/datos/bagging_bajas/73')
SALIDA = Path('C:/Users/keila/datos/params_raros')
VENTANAS = {'ago_sep': ([201903, 201904, 201905, 201906], [201908, 201909]),
            'julio': ([201902, 201903, 201904, 201905], [201907])}
VARIANTES = {   # nombre: (parámetros de entrenamiento extra, max_bin del dataset, árboles)
    'ps50': ({'path_smooth': 50.0}, 255, 400),
    'extra': ({'extra_trees': True}, 255, 400),
    'extra800': ({'extra_trees': True}, 255, 800),          # extra_trees suele pedir más árboles (pedido de KSZ)
    'bynode': ({'feature_fraction_bynode': 0.5}, 255, 400),
    'bin63': ({}, 63, 400),
}
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900


def leer(train, meses, clases):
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
    X_m = {}
    for m in meses:
        X = rp.mod.armar_variables(meses_df, m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m


def correr_ventana(nombre, clases):
    if all((SALIDA / v / f'semillas_{m}.npy').exists() for v in VARIANTES for m in VENTANAS[nombre][1]):
        return
    X, y, w, nombres, X_m = leer(*VENTANAS[nombre], clases)
    datasets = {}
    if nombre == 'ago_sep':
        # Control (1 semilla): sin parámetros extra tiene que reproducir el 73 guardado (semilla 100).
        datasets[255] = rp.lgb.Dataset(X, label=y, weight=w, feature_name=nombres, free_raw_data=False,
                                       params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}).construct()
        mo = rp.lgb.train(rp.mod.parametros_lgb(rp.HP, 100), datasets[255], num_boost_round=rp.ARBOLES)
        dif = max(float(np.abs(mo.predict(Xp) - np.load(REF_73 / f'semillas_{m}.npy')[0]).max())
                  for m, (ids, Xp) in X_m.items())
        print('Control contra el 73 guardado (semilla 100): diferencia máxima', dif, flush=True)
        if dif > 1e-6:
            raise SystemExit('El control no reproduce el 73: se frena.')
    for v, (extra, max_bin, arboles) in VARIANTES.items():
        if all((SALIDA / v / f'semillas_{m}.npy').exists() for m in X_m):
            continue
        t = time.perf_counter()
        if max_bin not in datasets:
            datasets[max_bin] = rp.lgb.Dataset(X, label=y, weight=w, feature_name=nombres, free_raw_data=False,
                                               params={'max_bin': max_bin, 'feature_pre_filter': False,
                                                       'verbosity': -1}).construct()
        por_semilla = {m: [] for m in X_m}
        for s in SEMILLAS:
            p = {**rp.mod.parametros_lgb(rp.HP, s), **extra}  # LA ÚNICA diferencia con el 73
            mo = rp.lgb.train(p, datasets[max_bin], num_boost_round=arboles)
            for m, (ids, Xp) in X_m.items():
                por_semilla[m].append(mo.predict(Xp))
        for m, (ids, Xp) in X_m.items():
            (SALIDA / v).mkdir(parents=True, exist_ok=True)
            np.save(SALIDA / v / f'semillas_{m}.npy', np.array(por_semilla[m]))
            pd.Series(ids).to_csv(SALIDA / v / f'clientes_{m}.csv', index=False)
        print(f'{nombre} {v}: {time.perf_counter() - t:.0f} s', flush=True)


def pred(carpeta, m):
    arr = np.load(carpeta / f'semillas_{m}.npy')
    ids = pd.read_csv(carpeta / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def juzgar(v, clases):
    fila = {'variante': v, 'parametro': VARIANTES[v][0] or {'max_bin': VARIANTES[v][1]}, 'arboles': VARIANTES[v][2]}
    for m in MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = pred(SALIDA / v, m), pred(REF_73, m)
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
    return fila


def main():
    clases = ri.clases_2019()
    for nombre in VENTANAS:
        correr_ventana(nombre, clases)
    res = {v: juzgar(v, clases) for v in VARIANTES}
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


if __name__ == '__main__':
    main()
