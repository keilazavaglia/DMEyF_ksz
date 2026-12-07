"""Rojo ÷ deuda y saldo/consumo ÷ límite en 2020 (EXPLORATORIO, "off the record": no decide, informa).

Mismas variantes que las pruebas oficiales de 2019 (auto_research/ticket_rojo_4m 'rojo_deuda', +0,29 M, y
auto_research/limite_4m 'limite', +0,30 M; las dos empate), con el esquema de exploratorio_2020/recencia_maximos:
modelo 4m, ventana de 4 meses (m-5..m-2), R1, clase por presencia, 10 semillas, 202001-202004, contra el 4m guardado
(C:/Users/keila/datos/optuna_largo/2020/modelo_4m_v4). Regla del 2 x 2 (solo informa): gana con media >= +2,7 M por
mes a 3.900 y >= 3 de 4 meses.
Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/rojo_limite_2020/correr.py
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


cj = cargar('cj', PY / 'exploratorio_2020' / 'comparacion_jaqui' / 'correr_r1.py')   # clases, medir_mes
tr = cargar('tr', PY / 'auto_research' / 'ticket_rojo_4m' / 'correr.py')            # extra('rojo_deuda')
li = cargar('li', PY / 'auto_research' / 'limite_4m' / 'correr.py')                 # extra('limite')
rep, mod = cj.rep, cj.mod
HP, ARBOLES = tr.rc.HP, tr.rc.ARBOLES                                               # modelo 4m

REFERENCIA = Path('C:/Users/keila/datos/optuna_largo/2020/modelo_4m_v4')
SALIDA = Path('C:/Users/keila/datos/rojo_limite_2020')
VENTANA = 4
VARIANTES = {'rojo_deuda': tr.extra, 'limite': li.extra}


def predecir(m, rotas, pres, variante):
    """Como exploratorio_2020/recencia_maximos/correr.predecir, con las columnas de la variante."""
    t0 = time.perf_counter()
    extra = VARIANTES[variante]
    train = [rep.mes_mas(m, -k) for k in range(VENTANA + 1, 1, -1)]                 # m-5 .. m-2
    necesarios = sorted(x for x in {rep.mes_mas(x, -k) for x in train + [m] for k in range(3)}
                        if (rep.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente')
                for x in necesarios}
    rep.reparar(meses_df, rotas, 'R1')

    def armar(x):
        X = mod.armar_variables(meses_df, x)
        return pd.concat([X, extra(variante, meses_df, x, X.index)], axis=1)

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
    X_m = X_m_df[nombres].to_numpy(np.float32)
    pred = np.zeros(len(X_m))
    for s in rep.SEMILLAS:
        modelo = lgb.train(mod.parametros_lgb(HP, s), dtrain, num_boost_round=ARBOLES)
        pred += modelo.predict(X_m) / len(rep.SEMILLAS)
    return pd.DataFrame({'numero_de_cliente': X_m_df.index, 'prob': pred}), len(nombres), time.perf_counter() - t0


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert list(rep.SEMILLAS) == list(range(100, 110))
    rotas = rep.detectar_rotas(max(cj.inf.MESES))       # igual que la referencia (causal)
    pres = cj.clases_presencia()
    cj.verificar_presencia(pres)
    filas, resumen = [], {}
    for m in cj.MESES_2020:
        filas.append({'variante': 'modelo_4m', **cj.medir_mes(m, pd.read_csv(REFERENCIA / f'pred_{m}.csv'))})
    for v in VARIANTES:
        (SALIDA / v).mkdir(parents=True, exist_ok=True)
        for m in cj.MESES_2020:
            ruta = SALIDA / v / f'pred_{m}.csv'
            if not ruta.exists():
                pred, nvars, seg = predecir(m, rotas, pres, v)
                pred.to_csv(ruta, index=False)
                print(f'{v} {m}: {nvars} variables, {seg:.0f} s', flush=True)
            filas.append({'variante': v, **cj.medir_mes(m, pd.read_csv(ruta))})
    r = pd.DataFrame(filas)
    ref = r[r.variante == 'modelo_4m'].set_index('mes')['ganancia_3900']
    r['dif_3900'] = r['ganancia_3900'] - r['mes'].map(ref)
    r.to_csv(AQUI / 'resultados.csv', index=False)
    pd.set_option('display.width', 220)
    print(r.to_string(index=False), flush=True)
    for v in VARIANTES:
        d = r[r.variante == v]['dif_3900']
        media, gana = d.mean() / 1e6, int((d > 0).sum())
        resumen[v] = {'media_M': media, 'gana_meses': gana, 'por_mes_M': list(d / 1e6),
                      'veredicto': 'GANA' if media >= 2.7 and gana >= 3 else 'no gana'}
        print(f'{v} 2020: media {media:+.1f} M por mes a 3.900, gana {gana} de 4 -> {resumen[v]["veredicto"]}',
              flush=True)
    (AQUI / 'resultado.json').write_text(json.dumps({'filas': r.to_dict(orient='records'), **resumen},
                                                    indent=1, default=float), encoding='utf-8')


if __name__ == '__main__':
    main()
