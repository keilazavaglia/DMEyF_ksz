"""EXPLORATORIO 2020: tendencia de 6 meses sobre el 73 + R1 (plan.md de esta carpeta).

Mismo 73 + R1 que el exploratorio de inflación (receta, 10 semillas, ventana de 4 meses de train hasta m-2),
MÁS 27 columnas de tendencia de las 9 variables principales sobre 6 meses (m-5 .. m): pendiente / nivel,
coeficiente de variación y meses seguidos en baja (0 a 5). La función es la misma de auto_research/tendencia.

Pareo estricto: las 602 variables del 73 se arman con los mismos meses cargados que la referencia (k < 3) y la
misma reparación R1. Las columnas de tendencia salen de una carga aparte, solo de las 9 variables, con los
meses que hagan falta (k < 6) y R1 aplicado a esas 9.

Referencia guardada (no se reentrena): 202004-05 en datos/inflacion_2020/nominal, 202006-09 en
datos/rotas_reparar/R1. Meses: 202004 a 202009. No toca el pipeline ni lo oficial de 2019.

Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/tendencia6/correr.py
(retoma: los meses ya guardados no se vuelven a entrenar; al final evalúa)
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
PY = AQUI.parents[1]


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


INF = cargar('inflacion', PY / 'exploratorio_2020' / 'inflacion' / 'correr.py')   # rep (73, R1, detector)
rep, mod = INF.rep, INF.mod
TEND = cargar('tendencia', PY / 'auto_research' / 'tendencia' / 'correr.py')      # función tendencia()
TEND.VENTANA = 6
TEND.MIN_PUNTOS = 4            # con menos de 4 de los 6 meses con dato, pendiente y CV quedan vacías
sys.path.insert(0, str(PY / 'auto_research'))
import evaluar as ev                                                              # noqa: E402

SALIDA = Path('C:/Users/keila/datos/tendencia6_2020')
MESES = INF.MESES                                     # 202004 .. 202009
CORTE = 3900
MARGEN = 1.6e6


def referencia(m):
    ruta = (INF.SALIDA / 'nominal' if m in (202004, 202005) else INF.R1_GUARDADO) / f'pred_{m}.csv'
    return pd.read_csv(ruta)


def predecir(m, rotas):
    train = [rep.mes_mas(m, -k) for k in range(rep.VENTANA + 1, 1, -1)]
    # (1) las 602 del 73: exactamente como la referencia
    necesarios = sorted({rep.mes_mas(x, -k) for x in train + [m] for k in range(3)})
    meses_df = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente')
                for x in necesarios}
    rep.reparar(meses_df, rotas, 'R1')
    # (2) tendencia: solo las 9 variables, meses m-5 .. m de cada mes, R1 sobre esas 9
    t0 = time.perf_counter()
    meses_t = sorted(x for x in {rep.mes_mas(x, -k) for x in train + [m] for k in range(TEND.VENTANA)}
                     if (rep.HISTORIA / f'{x}.parquet').exists())
    cols = ['numero_de_cliente'] + TEND.VARIABLES
    meses_v = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet', columns=cols).set_index('numero_de_cliente')
               for x in meses_t}
    rotas9 = {k: [v for v in lst if v in TEND.VARIABLES] for k, lst in rotas.items()}
    rep.reparar(meses_v, rotas9, 'R1')
    seg_tend = time.perf_counter() - t0

    def variables(x):
        X = mod.armar_variables(meses_df, x)
        return pd.concat([X, TEND.tendencia(meses_v, x).reindex(X.index)], axis=1)

    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = pd.read_parquet(rep.ORACULO / f'clase_{x}.parquet').set_index('numero_de_cliente')['clase_ternaria']
        X = variables(x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', mod.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                         weight=np.concatenate(w_tr), feature_name=nombres,
                         params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                         free_raw_data=True).construct()
    del X_tr
    X_m_df = variables(m)
    ids, X_m = X_m_df.index, X_m_df[nombres].to_numpy(np.float32)
    pred, imp = np.zeros(len(X_m)), np.zeros(len(nombres))
    for s in rep.SEMILLAS:
        modelo = lgb.train(mod.parametros_lgb(rep.HP, s), dtrain, num_boost_round=rep.ARBOLES)
        pred += modelo.predict(X_m) / len(rep.SEMILLAS)
        imp += modelo.feature_importance('gain')
    imp = pd.Series(imp, index=nombres)
    nuevas = imp[[c for c in nombres if c.endswith(('_pend6', '_cv6', '_nbaja'))]]
    info = {'segundos_tendencia': round(seg_tend, 1), 'parte_importancia_tendencia_%': round(100 * nuevas.sum() / imp.sum(), 2),
            'puesto_mejor_tendencia': int(imp.rank(ascending=False)[nuevas.idxmax()]), 'mejor': nuevas.idxmax()}
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': pred}), info


def metricas(p, c):
    d = c.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    assert len(d) == len(c)
    es = (d['clase_ternaria'] == 'BAJA+2').to_numpy()
    lista = es[:CORTE]
    maxima = es.sum() * 1_072_500
    g = float(np.where(lista, 1_072_500, -27_500).sum())
    e = ev.evaluar(p, c)
    return {'BAJA+2': int(es.sum()), '3900_M': g / 1e6, '3900_%max': 100 * g / maxima,
            'meseta_M': e['ganancia_meseta'] / 1e6, 'auc': e['auc'],
            'precision_%': 100 * lista.mean(), 'recall_%': 100 * lista.sum() / es.sum()}


def main():
    rotas = rep.detectar_rotas(max(MESES))
    print('Rotas detectadas:', {m: len(v) for m, v in rotas.items() if v}, flush=True)
    for m in MESES:
        ruta = SALIDA / f'pred_{m}.csv'
        if ruta.exists():
            continue
        t = time.perf_counter()
        pred, info = predecir(m, rotas)
        SALIDA.mkdir(parents=True, exist_ok=True)
        pred.to_csv(ruta, index=False)
        print(f'tendencia6 {m}: {time.perf_counter() - t:.0f} s', json.dumps(info), flush=True)
    filas = []
    for m in MESES:
        c = pd.read_parquet(rep.ORACULO / f'clase_{m}.parquet')[['numero_de_cliente', 'clase_ternaria']]
        r, n = metricas(referencia(m), c), metricas(pd.read_csv(SALIDA / f'pred_{m}.csv'), c)
        filas.append({'mes': m, 'BAJA+2': r['BAJA+2'], 'delta_3900_M': n['3900_M'] - r['3900_M'],
                      'delta_meseta_M': n['meseta_M'] - r['meseta_M'],
                      'ref_%max': r['3900_%max'], 'tend_%max': n['3900_%max'],
                      'auc_ref': r['auc'], 'auc_tend': n['auc'],
                      'prec_ref': r['precision_%'], 'prec_tend': n['precision_%'],
                      'recall_ref': r['recall_%'], 'recall_tend': n['recall_%']})
    t = pd.DataFrame(filas)
    media, gana = t['delta_3900_M'].mean(), int((t['delta_3900_M'] > 0).sum())
    auc_ok = t['auc_tend'].mean() >= t['auc_ref'].mean()
    if media >= MARGEN / 1e6 and gana >= 4 and auc_ok:
        resultado = 'mejora'
    elif abs(media) < MARGEN / 1e6:
        resultado = 'empate'
    else:
        resultado = 'pierde'
    t.to_csv(AQUI / 'resultados.csv', index=False)
    resumen = {'delta_3900_media_M': round(media, 2), 'meses_que_gana': gana, 'auc_medio_no_baja': bool(auc_ok),
               'delta_meseta_media_M': round(t['delta_meseta_M'].mean(), 2),
               'peor_mes_%max': {'ref': [int(t.loc[t['ref_%max'].idxmin(), 'mes']),
                                         round(t['ref_%max'].min(), 2)],
                                 'tend': [int(t.loc[t['tend_%max'].idxmin(), 'mes']), round(t['tend_%max'].min(), 2)]},
               'resultado': resultado}
    (AQUI / 'resultado.json').write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding='utf-8')
    print(t.round(3).to_string(index=False))
    print(json.dumps(resumen, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
