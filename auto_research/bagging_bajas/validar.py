"""Bagging de las bajas sobre el 73, con la regla de 3 meses de 2019 y 10 semillas (plan.md de esta carpeta).

Tres configuraciones, entrenadas con las MISMAS 10 semillas (100-109) y la misma ventana:
  73 : la receta del 73 tal cual (pos_bagging 0,732, neg_bagging 0,0732, pesos BAJA+2 = 2, resto 1).
  A  : pos_bagging_fraction = 1 y neg_bagging_fraction = 0,10 (cada árbol ve TODAS las bajas y el 10 % de CONTINUA).
  B  : A + peso 10 en CONTINUA (BAJA+2 = 2 y BAJA+1 = 1 como en el 73).
Julio con train 201902-05; agosto y septiembre con train 201903-06. Octubre (201910) no se predice.

Control (sin costo extra): el promedio de las semillas 100-104 del "73" tiene que reproducir las predicciones
guardadas del 73 en julio, agosto y septiembre. Si no, se frena antes de juzgar.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/bagging_bajas/validar.py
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
import reparar as rp                                           # noqa: E402  (carga el script del 73: rp.mod, rp.HP)
import rotura_inducida as ri                                   # noqa: E402  (clases_2019)

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402

SEMILLAS = list(range(100, 110))                               # 10 semillas; las 5 primeras son las del 73
SALIDA = Path('C:/Users/keila/datos/bagging_bajas')            # fuera de OneDrive
TRAIN = {'julio': [201902, 201903, 201904, 201905], 'ago_sep': [201903, 201904, 201905, 201906]}
PREDICE = {'julio': [201907], 'ago_sep': [201908, 201909]}
GUARDADO_73 = {201907: RAIZ / 'rejuicio/julio/073/pred_201907.csv', 201908: RAIZ / 'iteraciones/073/pred_201908.csv',
               201909: RAIZ / 'iteraciones/073/test/pred_201909.csv'}
VARIANTES = {   # nombre: (pos_bagging, neg_bagging, peso CONTINUA)
    '73': (None, None, 1.0),                                   # None = lo que pone parametros_lgb del 73
    'A': (1.0, 0.10, 1.0),
    'B': (1.0, 0.10, 10.0),
}
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900


def ventana(nombre, clases):
    """Arma el Dataset de train (una vez por ventana) y las X de los meses a predecir."""
    train, meses = TRAIN[nombre], PREDICE[nombre]
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())      # 201812 no existe: lag vacío, como en el 73
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    X_tr, y_tr, cl_tr = [], [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = rp.mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any()
        X_tr.append(X)
        y_tr.append(cl.isin(rp.mod.CLASES_POSITIVAS).astype('int8'))
        cl_tr.append(cl.to_numpy())
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    clase = np.concatenate(cl_tr)
    peso_base = np.where(clase == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0).astype(np.float32)
    dtrain = rp.lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(), weight=peso_base,
                            feature_name=nombres,
                            params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                            free_raw_data=True).construct()
    del X_tr
    X_meses = {m: rp.mod.armar_variables(meses_df, m) for m in meses}
    return dtrain, clase, peso_base, X_meses, nombres


def correr_ventana(nombre, clases):
    hechos = all((SALIDA / v / f'semillas_{m}.npy').exists() for v in VARIANTES for m in PREDICE[nombre])
    if hechos:
        return
    dtrain, clase, peso_base, X_meses, nombres = ventana(nombre, clases)
    X_np = {m: X_meses[m][nombres].to_numpy(np.float32) for m in X_meses}
    for v, (pos, neg, peso_continua) in VARIANTES.items():
        t = time.perf_counter()
        peso = peso_base.copy()
        peso[clase == 'CONTINUA'] = peso_continua
        dtrain.set_weight(peso)                                # B: CONTINUA pesa 10; 73 y A: pesos del 73
        por_semilla = {m: [] for m in X_meses}
        for s in SEMILLAS:
            p = rp.mod.parametros_lgb(rp.HP, s)
            if pos is not None:
                p['pos_bagging_fraction'] = pos
                p['neg_bagging_fraction'] = neg
            modelo = rp.lgb.train(p, dtrain, num_boost_round=rp.ARBOLES)
            for m in X_meses:
                por_semilla[m].append(modelo.predict(X_np[m]))
        for m in X_meses:
            (SALIDA / v).mkdir(parents=True, exist_ok=True)
            np.save(SALIDA / v / f'semillas_{m}.npy', np.array(por_semilla[m]))
            pd.Series(X_meses[m].index).to_csv(SALIDA / v / f'clientes_{m}.csv', index=False)
        print(f'{nombre} {v}: {time.perf_counter() - t:.0f} s', flush=True)


def pred(v, m, semillas=None):
    arr = np.load(SALIDA / v / f'semillas_{m}.npy')
    if semillas is not None:
        arr = arr[:semillas]
    ids = pd.read_csv(SALIDA / v / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def juzgar(v, ref, clases):
    fila = {'variante': v, 'contra': ref}
    for m in MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = pred(v, m), pred(ref, m)
        en, evv = ev.evaluar(pn, c), ev.evaluar(pv, c)
        fila[f'delta_{m}'] = en['ganancia_meseta'] - evv['ganancia_meseta']
        fila[f'delta_3900_{m}'] = gan_corte(pn, c) - gan_corte(pv, c)
        fila[f'delta_top5k_{m}'] = top_bajas(pn, c) - top_bajas(pv, c)
        fila[f'auc_{m}'] = en['auc']
        fila[f'auc_ref_{m}'] = evv['auc']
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
    for nombre in ('julio', 'ago_sep'):
        correr_ventana(nombre, clases)

    # Control: las semillas 100-104 del "73" reproducen el 73 guardado
    difs = {}
    for m in MESES:
        g = pd.read_csv(GUARDADO_73[m]).merge(pred('73', m, semillas=5), on='numero_de_cliente', suffixes=('_g', '_n'))
        difs[m] = float((g['prob_g'] - g['prob_n']).abs().max())
    print('Control (semillas 100-104 contra el 73 guardado):', difs, flush=True)
    if max(difs.values()) > 1e-6:
        print('El control NO reproduce el 73: se frena antes de juzgar.', flush=True)
        return

    salida = {'control': difs,
              'A_vs_73': juzgar('A', '73', clases),       # deciden
              'B_vs_73': juzgar('B', '73', clases),
              'B_vs_A': juzgar('B', 'A', clases)}          # descriptivo: el efecto del peso 10 solo
    (AQUI / 'resultado.json').write_text(json.dumps(salida, indent=1), encoding='utf-8')
    print(json.dumps(salida, indent=1), flush=True)


if __name__ == '__main__':
    main()
