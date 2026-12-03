"""max_depth sobre el modelo 73, con la regla de 3 meses de 2019 (plan.md de esta carpeta).

Dos usos, siempre de a uno (nada en paralelo):

  Paso 1, medir (y control a la vez):
    .venv/Scripts/python.exe -u auto_research/max_depth/validar.py medir
    Entrena el 73 tal cual (train 201903-06, 5 semillas, 400 árboles), predice 201908 y
    (a) controla que reproduce iteraciones/073/pred_201908.csv; (b) mide la profundidad y las hojas
    de los 2.000 árboles (5 semillas x 400). Guarda los modelos para no tener que reentrenar.

  Paso 2, una variante:
    .venv/Scripts/python.exe -u auto_research/max_depth/validar.py --max-depth 8
    Igual que el 73 con UNA sola diferencia: max_depth = N. Julio (train 201902-05), agosto y
    septiembre (train 201903-06), 5 semillas (100-104), pareado contra las predicciones guardadas del 73.
    Octubre (201910) no se predice.
"""
import argparse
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

SEMILLAS = list(range(100, 105))
SALIDA = Path('C:/Users/keila/datos/max_depth')                # fuera de OneDrive
TRAIN = {'julio': [201902, 201903, 201904, 201905], 'ago_sep': [201903, 201904, 201905, 201906]}
PREDICE = {'julio': [201907], 'ago_sep': [201908, 201909]}
VIGENTE = {201907: RAIZ / 'rejuicio/julio/073/pred_201907.csv', 201908: RAIZ / 'iteraciones/073/pred_201908.csv',
           201909: RAIZ / 'iteraciones/073/test/pred_201909.csv'}
MARGEN = 1.9e6
CORTE = 3900


def entrenar(train, meses, profundidad, clases):
    """Entrena las 5 semillas del 73 (con max_depth si profundidad no es None). Devuelve modelos y X de cada mes."""
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())      # 201812 no existe: lag vacío, como en el 73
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
    dtrain = rp.lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                            weight=np.concatenate(w_tr), feature_name=nombres,
                            params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                            free_raw_data=True).construct()
    del X_tr
    modelos = []
    for s in SEMILLAS:
        p = rp.mod.parametros_lgb(rp.HP, s)
        if profundidad is not None:
            p['max_depth'] = profundidad                       # LA ÚNICA diferencia con el 73
        modelos.append(rp.lgb.train(p, dtrain, num_boost_round=rp.ARBOLES))
    X_meses = {m: rp.mod.armar_variables(meses_df, m) for m in meses}
    return modelos, X_meses, nombres


def predecir(modelos, X_meses, nombres, carpeta):
    rutas = {}
    for m, X_df in X_meses.items():
        X_m = X_df[nombres].to_numpy(np.float32)
        pred = sum(mo.predict(X_m) for mo in modelos) / len(modelos)
        carpeta.mkdir(parents=True, exist_ok=True)
        rutas[m] = carpeta / f'pred_{m}.csv'
        pd.DataFrame({'numero_de_cliente': X_df.index, 'prob': pred}).to_csv(rutas[m], index=False)
    return rutas


def profundidades(modelo):
    """Por árbol: profundidad (aristas de la raíz a la hoja más honda) y cantidad de hojas."""
    def hondo(nodo):
        if 'left_child' not in nodo:                       # hoja (los nodos internos tienen hijos)
            return 0
        return 1 + max(hondo(nodo['left_child']), hondo(nodo['right_child']))
    filas = []
    for t in modelo.dump_model()['tree_info']:
        filas.append({'profundidad': hondo(t['tree_structure']), 'hojas': t['num_leaves']})
    return filas


def medir():
    clases = ri.clases_2019()
    t = time.perf_counter()
    modelos, X_meses, nombres = entrenar(TRAIN['ago_sep'], [201908], None, clases)
    rutas = predecir(modelos, X_meses, nombres, SALIDA / 'control')
    for s, mo in zip(SEMILLAS, modelos):
        mo.save_model(str(SALIDA / 'control' / f'modelo_73_semilla{s}.txt'))
    print(f'control: {time.perf_counter() - t:.0f} s', flush=True)

    p_c, p_v = pd.read_csv(rutas[201908]), pd.read_csv(VIGENTE[201908])
    x = p_v.merge(p_c, on='numero_de_cliente', suffixes=('_v', '_c'))
    dif = float((x['prob_v'] - x['prob_c']).abs().max())
    print('Control 201908: diferencia máxima contra el 73 guardado =', dif, flush=True)

    filas = []
    for s, mo in zip(SEMILLAS, modelos):
        for i, f in enumerate(profundidades(mo)):
            filas.append({'semilla': s, 'arbol': i, **f})
    d = pd.DataFrame(filas)
    d.to_csv(AQUI / 'profundidades_73.csv', index=False)
    prof = d['profundidad']
    resumen = {
        'control_dif_max': dif, 'control_ok': dif <= 1e-6, 'arboles': len(d),
        'prof_max': int(prof.max()), 'prof_mediana': float(prof.median()),
        'prof_p10': float(prof.quantile(.10)), 'prof_p90': float(prof.quantile(.90)),
        'prof_p95': float(prof.quantile(.95)),
        'frac_mayor_8': float((prof > 8).mean()), 'frac_mayor_10': float((prof > 10).mean()),
        'frac_mayor_12': float((prof > 12).mean()), 'frac_mayor_14': float((prof > 14).mean()),
        'hojas_mediana': float(d['hojas'].median()), 'frac_122_hojas': float((d['hojas'] == 122).mean()),
        'prof_mediana_primeros_50': float(d[d.arbol < 50]['profundidad'].median()),
        'prof_mediana_ultimos_50': float(d[d.arbol >= 350]['profundidad'].median()),
        'tabla': {int(k): int(v) for k, v in prof.value_counts().sort_index().items()},
    }
    (AQUI / 'profundidades_resumen.json').write_text(json.dumps(resumen, indent=1), encoding='utf-8')
    print(json.dumps(resumen, indent=1), flush=True)


def gan_corte(pred, clase):
    d = clase.merge(pred, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def variante(profundidad):
    clases = ri.clases_2019()
    carpeta = SALIDA / f'md{profundidad}'
    rutas, hojas = {}, []
    for nombre in ('julio', 'ago_sep'):
        t = time.perf_counter()
        modelos, X_meses, nombres = entrenar(TRAIN[nombre], PREDICE[nombre], profundidad, clases)
        rutas.update(predecir(modelos, X_meses, nombres, carpeta / nombre))
        hojas += [f['hojas'] for mo in modelos for f in profundidades(mo)]
        print(f'{nombre}: {time.perf_counter() - t:.0f} s', flush=True)
    fila = {'max_depth': profundidad, 'hojas_mediana': float(np.median(hojas)),
            'frac_122_hojas': float(np.mean(np.array(hojas) == 122))}
    for m in (201907, 201908, 201909):
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = pd.read_csv(rutas[m]), pd.read_csv(VIGENTE[m])
        en, evv = ev.evaluar(pn, c), ev.evaluar(pv, c)
        fila[f'delta_{m}'] = en['ganancia_meseta'] - evv['ganancia_meseta']
        fila[f'delta_3900_{m}'] = gan_corte(pn, c) - gan_corte(pv, c)
        fila[f'delta_top5k_{m}'] = top_bajas(pn, c) - top_bajas(pv, c)
        fila[f'auc_{m}'] = en['auc']
        fila[f'auc_73_{m}'] = evv['auc']
    d = [fila[f'delta_{m}'] for m in (201907, 201908, 201909)]
    fila['delta_media'] = float(np.mean(d))
    fila['delta_3900_media'] = float(np.mean([fila[f'delta_3900_{m}'] for m in (201907, 201908, 201909)]))
    fila['delta_top5k_media'] = float(np.mean([fila[f'delta_top5k_{m}'] for m in (201907, 201908, 201909)]))
    if all(x > 0 for x in d) and fila['delta_media'] >= MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'mantenido'
    elif abs(fila['delta_media']) < MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'empate'
    else:
        fila['resultado'] = 'descartado'
    (AQUI / f'resultado_md{profundidad}.json').write_text(json.dumps(fila, indent=1), encoding='utf-8')
    print(json.dumps(fila, indent=1), flush=True)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('modo', nargs='?', default=None, help='"medir" para el paso 1')
    a.add_argument('--max-depth', type=int, default=None)
    a = a.parse_args()
    if a.modo == 'medir':
        medir()
    elif a.max_depth:
        variante(a.max_depth)
    else:
        raise SystemExit('Usar "medir" o --max-depth N')
