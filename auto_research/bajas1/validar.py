"""BAJA+1 con menos importancia, tres variantes contra el 73 (plan.md de esta carpeta, versión 2).

Versión 2: la 1 usaba objective cross_entropy para las etiquetas blandas, y el control mostró que con
cross_entropy LightGBM APAGA el undersampling por árbol (pos/neg_bagging_fraction solo funcionan con binary).
Ahora la etiqueta blanda se arma con binary duplicando las filas de BAJA+1:
  una copia con etiqueta 1 y peso e, otra con etiqueta 0 y peso (1 - e).
La pérdida logística de la etiqueta blanda e es exactamente e * pérdida(1) + (1 - e) * pérdida(0): gradiente
p - e y hessiano p(1 - p), los mismos de cross_entropy. Con binary, el undersampling sigue funcionando: la copia
con etiqueta 1 se sortea con las bajas (0,732) y la de etiqueta 0 con las CONTINUA (0,0732), como cualquier negativa.

  soft05 : BAJA+1 duplicada, 1 con peso 0,5 y 0 con peso 0,5
  soft03 : BAJA+1 duplicada, 1 con peso 0,3 y 0 con peso 0,7
  peso03 : BAJA+1 una sola vez, etiqueta 1 con peso 0,3
En las tres: CONTINUA = 0 con peso 1, BAJA+2 = 1 con peso 2, objective binary, todo lo demás igual al 73.
10 semillas (100-109) contra el 73 con las mismas semillas (guardado en C:/Users/keila/datos/bagging_bajas/73).
Octubre (201910) no se predice.

Control (1 semilla, agosto-septiembre): el dataset sin duplicar, con los pesos del 73, reproduce el 73 guardado
(semilla 100). Si no, se frena.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/bajas1/validar.py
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
SALIDA = Path('C:/Users/keila/datos/bajas1')
TRAIN = {'julio': [201902, 201903, 201904, 201905], 'ago_sep': [201903, 201904, 201905, 201906]}
PREDICE = {'julio': [201907], 'ago_sep': [201908, 201909]}
VARIANTES = {   # nombre: (duplicar BAJA+1, etiqueta blanda o peso de BAJA+1)
    'soft05': (True, 0.5),
    'soft03': (True, 0.3),
    'peso03': (False, 0.3),
}
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900
DSP = {'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}


def leer(nombre, clases):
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
    X_m = {}
    for m in meses:
        X = rp.mod.armar_variables(meses_df, m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), np.concatenate(cl_tr), nombres, X_m


def dataset(X, clase, nombres, duplicar, valor):
    """Arma el Dataset de una variante. Pesos base: CONTINUA 1, BAJA+2 2."""
    y = np.where(clase == 'CONTINUA', 0.0, 1.0).astype(np.float32)
    w = np.where(clase == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0).astype(np.float32)
    b1 = clase == 'BAJA+1'
    if duplicar:
        w[b1] = valor                                          # copia con etiqueta 1 y peso e
        X = np.concatenate([X, X[b1]])
        y = np.concatenate([y, np.zeros(b1.sum(), np.float32)])               # copia con etiqueta 0
        w = np.concatenate([w, np.full(b1.sum(), 1 - valor, np.float32)])     # y peso 1 - e
    elif valor is not None:
        w[b1] = valor
    return rp.lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=DSP, free_raw_data=True).construct()


def entrenar(dtrain, semilla):
    return rp.lgb.train(rp.mod.parametros_lgb(rp.HP, semilla), dtrain, num_boost_round=rp.ARBOLES)


def control(X, clase, nombres, X_m):
    modelo = entrenar(dataset(X, clase, nombres, False, None), 100)
    salida = {}
    for m in (201908, 201909):
        ids, Xp = X_m[m]
        ref = np.load(REF_73 / f'semillas_{m}.npy')[0]
        assert (ids == pd.read_csv(REF_73 / f'clientes_{m}.csv').iloc[:, 0].to_numpy()).all()
        salida[m] = float(np.abs(modelo.predict(Xp) - ref).max())
    print('Control (dataset sin duplicar, pesos del 73) vs 73 semilla 100:', salida, flush=True)
    return max(salida.values()) <= 1e-6, salida


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def pred(carpeta, m):
    arr = np.load(carpeta / f'semillas_{m}.npy')
    ids = pd.read_csv(carpeta / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def juzgar(v, ref, clases):
    fila = {'variante': v, 'contra': str(ref.name)}
    for m in MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = pred(SALIDA / v, m), pred(ref, m)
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
    for nombre in ('ago_sep', 'julio'):                        # agosto-septiembre primero: ahí va el control
        X, clase, nombres, X_m = leer(nombre, clases)
        if nombre == 'ago_sep':
            ok, detalle = control(X, clase, nombres, X_m)
            (AQUI / 'control.json').write_text(json.dumps(detalle, indent=1), encoding='utf-8')
            if not ok:
                print('El control NO reproduce el 73: se frena.', flush=True)
                return
        for v, (duplicar, valor) in VARIANTES.items():
            if all((SALIDA / v / f'semillas_{m}.npy').exists() for m in X_m):
                continue
            t = time.perf_counter()
            dtrain = dataset(X, clase, nombres, duplicar, valor)
            por_semilla = {m: [] for m in X_m}
            for s in SEMILLAS:
                modelo = entrenar(dtrain, s)
                for m, (ids, Xp) in X_m.items():
                    por_semilla[m].append(modelo.predict(Xp))
            del dtrain
            for m, (ids, Xp) in X_m.items():
                (SALIDA / v).mkdir(parents=True, exist_ok=True)
                np.save(SALIDA / v / f'semillas_{m}.npy', np.array(por_semilla[m]))
                pd.Series(ids).to_csv(SALIDA / v / f'clientes_{m}.csv', index=False)
            print(f'{nombre} {v}: {time.perf_counter() - t:.0f} s', flush=True)
        del X

    res = {v: juzgar(v, REF_73, clases) for v in VARIANTES}
    res['soft03_vs_peso03'] = juzgar('soft03', SALIDA / 'peso03', clases)   # descriptivo: etiqueta contra peso
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res, indent=1), flush=True)


if __name__ == '__main__':
    main()
