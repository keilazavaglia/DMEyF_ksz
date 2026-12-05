"""Prueba 2 de la lista: RECENCIA Y MÁXIMOS contra el modelo 4m (plan y regla en plan.md, fijados antes de correr).

Una sola hipótesis (una familia de variables de una sola idea): el modelo 4m de siempre (602 variables, R1,
peso 2 a BAJA+2, r = 0,1, ventana de 4 meses, 10 semillas 100-109) MÁS 20 columnas calculadas sobre los datos
ya reparados por R1 (después de R1, antes de lags y deltas; son columnas nuevas, no se les sacan lags):

  <var>_mesescero  meses seguidos en 0 contando hacia atrás desde m (0 = la usó este mes; 3 = no la usa desde
                   hace 3 meses). Es lo mismo que "meses desde el último uso". Se corta en el primer mes que
                   no está cargado o en el que el cliente no estaba (historia disponible), hasta 6.
                   Vacío si la variable está vacía en m.
  <var>_ratiomax6  valor de m ÷ máximo de los últimos 6 meses (m-5 .. m, los que haya). 1 = está en su máximo;
                   0,2 = cayó al 20 % de su mejor mes. Vacío si el máximo es <= 0 o falta el dato.

La referencia NO se vuelve a entrenar: predicciones guardadas en C:/Users/keila/datos/optuna_4meses/modelo_4m.
Juez y reporte: los de siempre (optuna_4meses.correr.informe: regla vigente + métricas que no deciden + DUDOSO).
Octubre (201910) no se predice.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/recencia_maximos/correr.py
(retoma: lo que ya está guardado no se vuelve a entrenar)
"""
import importlib.util
import json
import sys
import time
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rc = cargar('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')   # hiperparámetros 4m, control, juez
o4, ts, rp, ri, mod = rc.o4, rc.ts, rc.rp, rc.ri, rc.mod

SALIDA = Path('C:/Users/keila/datos/recencia_maximos')
HISTORIA = 6        # meses que miran las variables nuevas: m-5 .. m

# "Uso": cantidades de operaciones. Si están en 0 varios meses seguidos, el cliente dejó de usar ese canal.
VARS_CERO = ['ctarjeta_visa_transacciones', 'ctarjeta_master_transacciones', 'ctarjeta_debito_transacciones',
             'cpayroll_trx', 'chomebanking_transacciones', 'cmobile_app_trx', 'ctransferencias_emitidas',
             'ctransferencias_recibidas', 'catm_trx', 'ccuenta_debitos_automaticos']
# "Nivel": montos y actividad total. Comparar con su propio máximo dice cuánto cayó respecto de su mejor mes.
VARS_MAX = ['mcaja_ahorro', 'mcuentas_saldo', 'mcuenta_corriente', 'mtarjeta_visa_consumo',
            'mtarjeta_master_consumo', 'Visa_mpagospesos', 'mpayroll', 'mtransferencias_recibidas',
            'mtransferencias_emitidas', 'ctrx_quarter']


def matriz(meses_df, mes, v, indice):
    """Clientes x HISTORIA meses (columna 0 = m-5, última = m). Vacío si el mes no está o el cliente no estaba."""
    cols = []
    for k in range(HISTORIA - 1, -1, -1):
        x = rp.mes_mas(mes, -k)
        if x in meses_df:
            cols.append(meses_df[x][v].reindex(indice).to_numpy('float64'))
        else:
            cols.append(np.full(len(indice), np.nan))
    return np.column_stack(cols)


def recencia_maximos(meses_df, mes):
    """20 columnas para los clientes del mes `mes` (solo usa meses <= mes)."""
    indice = meses_df[mes].index
    partes = {}
    for v in VARS_CERO:
        V = matriz(meses_df, mes, v, indice)
        cuenta = np.zeros(len(indice))
        sigue = np.ones(len(indice), dtype=bool)
        for j in range(HISTORIA - 1, -1, -1):             # desde m hacia atrás
            cero = (V[:, j] == 0)                          # NaN == 0 es False: un hueco corta la cuenta
            sigue &= cero
            cuenta += sigue
        cuenta[np.isnan(V[:, -1])] = np.nan
        partes[f'{v}_mesescero'] = cuenta
    for v in VARS_MAX:
        V = matriz(meses_df, mes, v, indice)
        with np.errstate(invalid='ignore', divide='ignore'), warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)  # fila toda vacía: nanmax avisa y da NaN
            maximo = np.nanmax(V, axis=1)
            r = np.where(maximo > 0, V[:, -1] / maximo, np.nan)
        partes[f'{v}_ratiomax6'] = r
    return pd.DataFrame(partes, index=indice).astype('float32')


def leer(train, meses, clases, rotas):
    """Como rechequeo_4m.leer('referencia', ...) (R1 + las 602 variables) más las 20 columnas nuevas."""
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(HISTORIA)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')                      # primero R1; las variables nuevas usan datos reparados

    def armar(x):
        X = mod.armar_variables(meses_df, x)
        return pd.concat([X, recencia_maximos(meses_df, x).reindex(X.index)], axis=1)

    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = armar(x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', mod.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    X_m = {}
    for m in meses:
        X = armar(m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m


def entrenar(clases, rotas, salida):
    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((salida / f'semillas_{m}.npy').exists() for m in meses):
            continue
        t = time.perf_counter()
        X, y, w, nombres, X_m = leer(train, meses, clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
        del X
        por = {m: [] for m in X_m}
        for s in ts.SEMILLAS:
            p = mod.parametros_lgb(rc.HP, s)
            assert p['objective'] == 'binary'
            mo = lgb.train(p, ds, num_boost_round=rc.ARBOLES)
            for m, (ids, Xp) in X_m.items():
                por[m].append(mo.predict(Xp))
            if s == ts.SEMILLAS[0]:                        # importancia de las nuevas (semilla 100), para el reporte
                imp = pd.Series(mo.feature_importance('gain'), index=nombres)
                rk = imp.rank(ascending=False)
                nuevas = [c for c in nombres if c.endswith(('_mesescero', '_ratiomax6'))]
                salida.mkdir(parents=True, exist_ok=True)
                pd.DataFrame({'gain': imp[nuevas], 'puesto': rk[nuevas].astype(int),
                              'pct_gain': imp[nuevas] / imp.sum()}).sort_values('puesto').to_csv(
                    salida / f'importancia_{ventana}.csv')
        salida.mkdir(parents=True, exist_ok=True)
        for m, (ids, Xp) in X_m.items():
            np.save(salida / f'semillas_{m}.npy', np.array(por[m]))
            pd.Series(ids).to_csv(salida / f'clientes_{m}.csv', index=False)
        print(f'recencia_maximos {ventana} ({train[0]}-{train[-1]}): {time.perf_counter() - t:.0f} s, '
              f'{len(nombres)} variables', flush=True)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    print('Hiperparámetros del modelo 4m:', rc.HP, 'árboles', rc.ARBOLES, flush=True)
    rc.control(clases, rotas)            # la referencia corrida con el código de rechequeo_4m reproduce la guardada
    entrenar(clases, rotas, SALIDA)
    f = o4.informe('modelo 4m + recencia y máximos', SALIDA, rc.REFERENCIA, clases)
    (AQUI / 'resultado.json').write_text(json.dumps(f, indent=1, ensure_ascii=False, default=float), encoding='utf-8')
    por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
    print(f'recencia_maximos: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
          f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f}', flush=True)


if __name__ == '__main__':
    main()
