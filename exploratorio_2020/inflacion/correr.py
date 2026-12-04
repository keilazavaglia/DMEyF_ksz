"""Corrección por inflación sobre el 73 + R1 en 2020 (EXPLORATORIO; plan en plan.md, fijado antes de correr).

Idea: los montos en pesos de 2020 valen menos que los de 2019 por la inflación. En 2019 (sobre el 69) se
probaron tres formas de "sacarle la inflación" a los montos y ninguna mejoró. Acá se repite lo mismo sobre
el 73 + R1 en los meses de 2020, con la ventana móvil de 4 meses del ensayo.

Ejemplo chico (un cliente con mcuentas_saldo = 100.000 en un mes donde la mediana de esa variable es 20.000
y el índice de precios de m-1 vale 1,8):
  - nominal       : 100.000                      (como está)
  - (a) mediana   : 100.000 / 20.000 = 5         ("5 veces lo típico de ese mes")
  - (b) percentil : 0,93                         (está por encima del 93 % de los clientes de ese mes)
  - (c) IPC       : 100.000 / 1,8 = 55.556       (pesos de diciembre de 2018)

Orden dentro de cada mes: primero R1 (las variables rotas toman el valor del mes anterior), después la
transformación de montos, después lags y deltas (así los deltas comparan montos ya corregidos).
Todo lo demás es reparar.py sin cambios: 73, hiperparámetros de la 7, 400 árboles, 10 semillas (100-109).

Uso (desde py, de a una variante por vez; cada mes tarda ~7-8 min):
  .venv/Scripts/python.exe -u exploratorio_2020/inflacion/correr.py control nominal a c b
  control = nominal en 202006: tiene que reproducir rotas_reparar R1 (si no, se frena todo).
"""
import importlib.util
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('rep', AQUI.parent / 'rotas_reparar' / 'reparar.py')
rep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rep)            # trae el 73 (rep.mod), el detector y la reparación R1
mod = rep.mod

SALIDA = Path('C:/Users/keila/datos/inflacion_2020')             # predicciones (fuera de OneDrive)
R1_GUARDADO = Path('C:/Users/keila/datos/rotas_reparar/R1')        # 73 + R1 nominal, 202006-09
MESES = [202004, 202005, 202006, 202007, 202008, 202009]

# IPC nacional INDEC, nivel general, variación mensual (fuentes en plan.md). 201812 a 201909: los mismos
# valores de auto_research/inflacion/c_ipc. Para el mes de datos m se usa el índice de m-1.
VAR_IPC = {201901: 0.029, 201902: 0.038, 201903: 0.047, 201904: 0.034, 201905: 0.031, 201906: 0.027,
           201907: 0.022, 201908: 0.040, 201909: 0.059, 201910: 0.033, 201911: 0.043, 201912: 0.037,
           202001: 0.023, 202002: 0.020, 202003: 0.033, 202004: 0.015, 202005: 0.015, 202006: 0.022,
           202007: 0.019, 202008: 0.027}
IPC = {201812: 1.0}
for _m in sorted(VAR_IPC):
    IPC[_m] = IPC[rep.mes_mas(_m, -1)] * (1 + VAR_IPC[_m])


def columnas_monto(df):
    """Igual que en auto_research/inflacion: variables que empiezan con m, Visa_m o Master_m."""
    return [c for c in df.columns if c not in mod.NO_VARIABLES
            and (c.startswith('m') or c.startswith(('Visa_m', 'Master_m')))]


def transf_a(df, mes):
    """(a) monto / mediana de la variable en el mes (copia de inflacion/a_mediana)."""
    for c in columnas_monto(df):
        x = df[c].astype('float64')
        med = x.median()
        if not med or np.isnan(med):
            med = x.abs().where(x != 0).median()
        if not med or np.isnan(med):
            med = 1.0
        df[c] = (x / abs(med)).astype('float32')


def transf_b(df, mes):
    """(b) rango percentil (0-1) dentro del mes; vacío queda vacío (copia de inflacion/b_percentil)."""
    cols = columnas_monto(df)
    df[cols] = df[cols].astype('float64').rank(pct=True).astype('float32')


def transf_c(df, mes):
    """(c) monto / índice IPC de m-1 (copia de inflacion/c_ipc, con la serie extendida a 2020)."""
    ind = IPC[rep.mes_mas(mes, -1)]
    for c in columnas_monto(df):
        df[c] = (df[c].astype('float64') / ind).astype('float32')


TRANSFORMACION = {'control': None, 'nominal': None, 'a': transf_a, 'b': transf_b, 'c': transf_c}


def predecir(variante, m, rotas):
    """Igual que rep.predecir con R1, más la transformación de montos después de reparar."""
    train = [rep.mes_mas(m, -k) for k in range(rep.VENTANA + 1, 1, -1)]
    necesarios = sorted({rep.mes_mas(x, -k) for x in train + [m] for k in range(3)})
    meses_df = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente')
                for x in necesarios}
    hecho = rep.reparar(meses_df, rotas, 'R1')
    t = time.perf_counter()
    if TRANSFORMACION[variante] is not None:
        for x, df in meses_df.items():
            TRANSFORMACION[variante](df, x)
    seg_transf = time.perf_counter() - t
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = pd.read_parquet(rep.ORACULO / f'clase_{x}.parquet').set_index('numero_de_cliente')['clase_ternaria']
        X = mod.armar_variables(meses_df, x)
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
    X_m_df = mod.armar_variables(meses_df, m)
    ids = X_m_df.index
    X_m = X_m_df[nombres].to_numpy(np.float32)
    pred = np.zeros(len(X_m))
    for s in rep.SEMILLAS:
        modelo = lgb.train(mod.parametros_lgb(rep.HP, s), dtrain, num_boost_round=rep.ARBOLES)
        pred += modelo.predict(X_m) / len(rep.SEMILLAS)
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': pred}), hecho, seg_transf


def main():
    rotas = rep.detectar_rotas(max(MESES))
    print('Rotas detectadas:', {m: len(v) for m, v in rotas.items() if v}, flush=True)
    for variante in sys.argv[1:]:
        if variante == 'control':
            meses = [202006]
        elif variante == 'nominal':
            meses = [m for m in MESES if not (R1_GUARDADO / f'pred_{m}.csv').exists()]   # 202004, 202005
        else:
            meses = MESES
        for m in meses:
            ruta = SALIDA / variante / f'pred_{m}.csv'
            if ruta.exists():
                print(f'{variante} {m}: ya estaba', flush=True)
                continue
            t = time.perf_counter()
            pred, hecho, seg_transf = predecir(variante, m, rotas)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            pred.to_csv(ruta, index=False)
            print(f'{variante} {m}: {time.perf_counter() - t:.0f} s (transformación {seg_transf:.1f} s), '
                  f'reparado {({k: len(v) for k, v in hecho.items()})}', flush=True)
            if variante == 'control':
                guardado = pd.read_csv(R1_GUARDADO / f'pred_{m}.csv')
                x = guardado.merge(pred, on='numero_de_cliente', suffixes=('_g', '_c'))
                dif = float((x['prob_g'] - x['prob_c']).abs().max())
                print(f'CONTROL: diferencia máxima contra R1 guardado = {dif:.2e}', flush=True)
                if len(x) != len(guardado) or dif > 1e-9:
                    raise SystemExit('El control no reproduce R1: se frena todo.')


if __name__ == '__main__':
    main()
