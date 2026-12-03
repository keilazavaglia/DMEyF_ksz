"""R1 (reparar rotas con el mes anterior) contra el 73 con la regla de 3 meses de 2019 (plan.md de esta carpeta).

Igual que el 73 del auto-research: julio con train 201902-05; agosto y septiembre con train 201903-06
(el mismo modelo predice los dos, como en iteraciones/073). 5 semillas (100-104). Octubre no se predice.
La única diferencia con el 73: antes de armar lags y deltas, las variables que el detector de perfil
(congelado con 2019) marca como rotas se reemplazan por el valor del mismo cliente en el mes anterior
(R1 de exploratorio_2020/rotas_reparar/reparar.py). En 2019 marca 201904 (2) y 201905 (7).

Control: "sin reparar" en agosto tiene que reproducir iteraciones/073/pred_201908.csv.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/rotas_r1/validar.py
"""
import importlib.util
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
import rotura_inducida as ri                                   # noqa: E402  (clases_2019)

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402

SEMILLAS = list(range(100, 105))
SALIDA = Path('C:/Users/keila/datos/rotas_r1')
CORRIDAS = {   # nombre: (variante, meses de train, meses a predecir)
    'control': ('control', [201903, 201904, 201905, 201906], [201908]),
    'julio': ('R1', [201902, 201903, 201904, 201905], [201907]),
    'ago_sep': ('R1', [201903, 201904, 201905, 201906], [201908, 201909]),
}
VIGENTE = {201907: RAIZ / 'rejuicio/julio/073/pred_201907.csv', 201908: RAIZ / 'iteraciones/073/pred_201908.csv',
           201909: RAIZ / 'iteraciones/073/test/pred_201909.csv'}
MARGEN = 1.9e6
CORTE = 3900


def correr(nombre, rotas, clases):
    variante, train, meses = CORRIDAS[nombre]
    rutas = {m: SALIDA / nombre / f'pred_{m}.csv' for m in meses}
    if all(r.exists() for r in rutas.values()):
        return rutas
    t = time.perf_counter()
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f"{x}.parquet").exists())      # 201812 no existe: lag vacío, como en el 73
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, variante)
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
    modelos = [rp.lgb.train(rp.mod.parametros_lgb(rp.HP, s), dtrain, num_boost_round=rp.ARBOLES) for s in SEMILLAS]
    for m in meses:
        X_m_df = rp.mod.armar_variables(meses_df, m)
        X_m = X_m_df[nombres].to_numpy(np.float32)
        pred = sum(mo.predict(X_m) for mo in modelos) / len(modelos)
        rutas[m].parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({'numero_de_cliente': X_m_df.index, 'prob': pred}).to_csv(rutas[m], index=False)
    print(f'{nombre}: {time.perf_counter() - t:.0f} s', flush=True)
    return rutas


def gan_corte(pred, clase):
    d = clase.merge(pred, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    print('Rotas detectadas:', {m: len(v) for m, v in rotas.items()}, flush=True)
    clases = ri.clases_2019()
    ctrl = correr('control', rotas, clases)
    p_c, p_v = pd.read_csv(ctrl[201908]), pd.read_csv(VIGENTE[201908])
    x = p_v.merge(p_c, on='numero_de_cliente', suffixes=('_v', '_c'))
    dif = float((x['prob_v'] - x['prob_c']).abs().max())
    print('Control 201908: diferencia máxima contra el 73 guardado =', dif, flush=True)
    if dif > 1e-6:
        print('El control NO reproduce el 73: se frena antes de correr R1.', flush=True)
        return
    rutas = {**correr('julio', rotas, clases), **correr('ago_sep', rotas, clases)}
    fila = {}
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
    (AQUI / 'resultado.json').write_text(json.dumps(fila, indent=1), encoding='utf-8')
    print(json.dumps(fila, indent=1), flush=True)


if __name__ == '__main__':
    main()
