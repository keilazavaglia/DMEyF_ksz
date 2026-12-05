"""Recencia y máximos en 2020 (EXPLORATORIO, "medio trampa": no decide, informa). Plan: plan.md de esta carpeta.

Misma idea que auto_research/recencia_maximos (prueba oficial en 2019): modelo 4m + 20 columnas de recencia y
máximos (mismas funciones, importadas de ahí). En 2020 hay historia completa (desde 201901), así que todos los
meses de train tienen sus 6 meses: es la prueba de la limitación principal del juez de 2019.

Referencia: modelo 4m con ventana de 4 meses en 202001-04, ya guardado (C:/Users/keila/datos/optuna_largo/2020/
modelo_4m_v4, hecho con comparacion_jaqui/correr_r1.predecir). Este script es una copia de ese predecir con UN
cambio: carga 6 meses de historia y agrega las 20 columnas. Mismas semillas (100-109), R1, clase por presencia.

Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/recencia_maximos/correr.py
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


cj = cargar('cj', PY / 'exploratorio_2020' / 'comparacion_jaqui' / 'correr_r1.py')   # predecir, clases, medir_mes
rm = cargar('rm', PY / 'auto_research' / 'recencia_maximos' / 'correr.py')          # recencia_maximos, HP del 4m
rep, mod = cj.rep, cj.mod

REFERENCIA = Path('C:/Users/keila/datos/optuna_largo/2020/modelo_4m_v4')
SALIDA = Path('C:/Users/keila/datos/recencia_maximos_2020')
VENTANA = 4


def predecir(m, rotas, pres):
    """cj.predecir(m, ventana=4, hp=4m, arboles=275) + las 20 columnas (historia de 6 meses)."""
    t0 = time.perf_counter()
    train = [rep.mes_mas(m, -k) for k in range(VENTANA + 1, 1, -1)]                 # m-5 .. m-2
    necesarios = sorted(x for x in {rep.mes_mas(x, -k) for x in train + [m] for k in range(rm.HISTORIA)}
                        if (rep.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente')
                for x in necesarios}
    rep.reparar(meses_df, rotas, 'R1')

    def armar(x):
        X = mod.armar_variables(meses_df, x)
        return pd.concat([X, rm.recencia_maximos(meses_df, x).reindex(X.index)], axis=1)

    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = cj.clase_de(x, pres)
        X = armar(x)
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
    X_m_df = armar(m)
    ids = X_m_df.index
    X_m = X_m_df[nombres].to_numpy(np.float32)
    pred = np.zeros(len(X_m))
    for s in rep.SEMILLAS:
        modelo = lgb.train(mod.parametros_lgb(rm.rc.HP, s), dtrain, num_boost_round=rm.rc.ARBOLES)
        pred += modelo.predict(X_m) / len(rep.SEMILLAS)
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': pred}), len(nombres), time.perf_counter() - t0


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert list(rep.SEMILLAS) == list(range(100, 110))
    rotas = rep.detectar_rotas(max(cj.inf.MESES))       # igual que la referencia (causal)
    pres = cj.clases_presencia()
    cj.verificar_presencia(pres)
    SALIDA.mkdir(parents=True, exist_ok=True)
    filas = []
    for m in cj.MESES_2020:
        ruta = SALIDA / f'pred_{m}.csv'
        if not ruta.exists():
            pred, nvars, seg = predecir(m, rotas, pres)
            pred.to_csv(ruta, index=False)
            print(f'{m}: {nvars} variables, {seg:.0f} s', flush=True)
        for nombre, carpeta in (('modelo_4m', REFERENCIA), ('recencia_maximos', SALIDA)):
            filas.append({'variante': nombre, **cj.medir_mes(m, pd.read_csv(carpeta / f'pred_{m}.csv'))})
    r = pd.DataFrame(filas)
    ref = r[r.variante == 'modelo_4m'].set_index('mes')['ganancia_3900']
    r['dif_3900'] = r['ganancia_3900'] - r['mes'].map(ref)
    r.to_csv(AQUI / 'resultados.csv', index=False)
    pd.set_option('display.width', 220)
    print(r.to_string(index=False), flush=True)
    d = r[r.variante == 'recencia_maximos']['dif_3900']
    media, gana = d.mean() / 1e6, int((d > 0).sum())
    veredicto = 'GANA' if media >= 2.7 and gana >= 3 else 'no gana'
    print(f'recencia_maximos 2020: media {media:+.1f} M por mes a 3.900, gana {gana} de 4 -> {veredicto}', flush=True)
    (AQUI / 'resultado.json').write_text(json.dumps({'filas': r.to_dict(orient='records'), 'media_M': media,
                                                     'gana_meses': gana, 'veredicto': veredicto},
                                                    indent=1, default=float), encoding='utf-8')


if __name__ == '__main__':
    main()
