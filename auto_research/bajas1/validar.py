"""BAJA+1 con menos importancia, tres variantes contra el 73 (plan.md de esta carpeta).

  soft05 : etiqueta blanda BAJA+1 = 0,5, objective cross_entropy (peso 1)
  soft03 : etiqueta blanda BAJA+1 = 0,3, objective cross_entropy (peso 1)
  peso03 : etiqueta 1 con peso 0,3 para BAJA+1, objective binary (como el 73)
En las tres: CONTINUA = 0 con peso 1, BAJA+2 = 1 con peso 2, todo lo demás igual al 73.
10 semillas (100-109) contra el 73 con las mismas semillas (guardado en C:/Users/keila/datos/bagging_bajas/73).
Julio (train 201902-05), agosto y septiembre (train 201903-06). Octubre (201910) no se predice.

Control previo (1 semilla, ventana agosto-septiembre): cross_entropy con etiquetas duras (BAJA+1 = 1) tiene que dar
lo mismo que el 73 (binary) con la semilla 100. Así se verifica que cross_entropy y el undersampling por árbol se
comportan igual que en el 73. Si no, se frena.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/bajas1/validar.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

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
SALIDA = Path('C:/Users/keila/datos/bajas1')
TRAIN = {'julio': [201902, 201903, 201904, 201905], 'ago_sep': [201903, 201904, 201905, 201906]}
PREDICE = {'julio': [201907], 'ago_sep': [201908, 201909]}
VARIANTES = {   # nombre: (objective, etiqueta BAJA+1, peso BAJA+1)
    'soft05': ('cross_entropy', 0.5, 1.0),
    'soft03': ('cross_entropy', 0.3, 1.0),
    'peso03': ('binary', 1.0, 0.3),
}
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900


def ventana(nombre, clases):
    train, meses = TRAIN[nombre], PREDICE[nombre]
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    X_tr, cl_tr = [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = rp.mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any()
        X_tr.append(X)
        cl_tr.append(cl.to_numpy())
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    clase = np.concatenate(cl_tr)
    y, w = etiquetas(clase, 1.0, 1.0)
    dtrain = rp.lgb.Dataset(X_tr.to_numpy(np.float32), label=y, weight=w, feature_name=nombres,
                            params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                            free_raw_data=True).construct()
    del X_tr
    X_m = {}
    for m in meses:
        X = rp.mod.armar_variables(meses_df, m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return dtrain, clase, X_m


def etiquetas(clase, etiqueta_b1, peso_b1):
    """CONTINUA 0 (peso 1), BAJA+2 1 (peso 2), BAJA+1 etiqueta_b1 (peso peso_b1)."""
    y = np.where(clase == 'CONTINUA', 0.0, np.where(clase == 'BAJA+2', 1.0, etiqueta_b1)).astype(np.float32)
    w = np.where(clase == 'BAJA+2', rp.mod.PESO_BAJA2, np.where(clase == 'BAJA+1', peso_b1, 1.0)).astype(np.float32)
    return y, w


def entrenar(dtrain, objetivo, semilla):
    p = rp.mod.parametros_lgb(rp.HP, semilla)
    p['objective'] = objetivo
    return rp.lgb.train(p, dtrain, num_boost_round=rp.ARBOLES)


def control(dtrain, clase, X_m):
    y, w = etiquetas(clase, 1.0, 1.0)
    dtrain.set_label(y)
    dtrain.set_weight(w)
    modelo = entrenar(dtrain, 'cross_entropy', 100)
    salida = {}
    for m in (201908, 201909):
        ids, X = X_m[m]
        ref = np.load(REF_73 / f'semillas_{m}.npy')[0]                 # semilla 100 del 73 (binary)
        ids_ref = pd.read_csv(REF_73 / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
        assert (ids == ids_ref).all()
        p = modelo.predict(X)
        salida[m] = {'dif_max': float(np.abs(p - ref).max()), 'spearman': float(spearmanr(p, ref)[0])}
    print('Control cross_entropy con etiquetas duras vs 73 (semilla 100):', salida, flush=True)
    return all(v['dif_max'] < 1e-3 and v['spearman'] >= 0.999 for v in salida.values()), salida


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def pred(carpeta, m):
    arr = np.load(carpeta / f'semillas_{m}.npy')
    ids = pd.read_csv(carpeta / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def juzgar(v, clases):
    fila = {'variante': v}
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
    # Agosto-septiembre primero: ahí va el control.
    for nombre in ('ago_sep', 'julio'):
        dtrain, clase, X_m = ventana(nombre, clases)
        if nombre == 'ago_sep':
            ok, detalle = control(dtrain, clase, X_m)
            (AQUI / 'control.json').write_text(json.dumps(detalle, indent=1), encoding='utf-8')
            if not ok:
                print('El control NO reproduce el 73: se frena antes de correr las variantes.', flush=True)
                return
        for v, (objetivo, etiqueta_b1, peso_b1) in VARIANTES.items():
            if all((SALIDA / v / f'semillas_{m}.npy').exists() for m in X_m):
                continue
            t = time.perf_counter()
            y, w = etiquetas(clase, etiqueta_b1, peso_b1)
            dtrain.set_label(y)
            dtrain.set_weight(w)
            por_semilla = {m: [] for m in X_m}
            for s in SEMILLAS:
                modelo = entrenar(dtrain, objetivo, s)
                for m, (ids, X) in X_m.items():
                    por_semilla[m].append(modelo.predict(X))
            for m, (ids, X) in X_m.items():
                (SALIDA / v).mkdir(parents=True, exist_ok=True)
                np.save(SALIDA / v / f'semillas_{m}.npy', np.array(por_semilla[m]))
                pd.Series(ids).to_csv(SALIDA / v / f'clientes_{m}.csv', index=False)
            print(f'{nombre} {v}: {time.perf_counter() - t:.0f} s', flush=True)

    res = {v: juzgar(v, clases) for v in VARIANTES}
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


if __name__ == '__main__':
    main()
