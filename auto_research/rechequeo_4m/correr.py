"""Re-chequeos con los hiperparámetros del modelo 4m (plan y regla en plan.md, fijados antes de correr).

Referencia: el modelo 4m (73 + R1 con los hiperparámetros de auto_research/optuna_4meses/hiperparametros.json),
predicciones guardadas en C:/Users/keila/datos/optuna_4meses/modelo_4m (10 semillas 100-109).
Cada variante cambia UNA cosa contra esa referencia:
  peso1        : peso 1 a BAJA+2 (en vez de 2)
  ventana6     : ventana de train más larga: julio 201901-05 (5 meses, el máximo posible), ago/sep 201901-06 (6)
  lag3         : + lag 3 de todas las variables (como lag3_69)
  tendencia    : + las 27 columnas de tendencia de 4 meses (auto_research/tendencia, 04/12)
  deltas_todas : + deltas absolutos (1 y 2) del resto de las variables (conteos, banderas, fechas), como en la
                 it. 21: así hay deltas de todas las variables (montos relativos, el resto absolutos)
Juez de siempre (julio, agosto, septiembre 2019; 10 semillas pareadas; regla de tanda_seis.juzgar) y métricas
de AUC con la marca DUDOSO (optuna_4meses.correr.informe).

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/rechequeo_4m/correr.py
(retoma: lo que ya está guardado no se vuelve a entrenar)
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
RAIZ = AQUI.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


o4 = cargar('optuna_4m', RAIZ / 'optuna_4meses' / 'correr.py')     # informe, leer_semillas, DSP
ten = cargar('tendencia', RAIZ / 'tendencia' / 'correr.py')         # función tendencia (27 columnas)
ts, rp, ri = o4.ts, o4.rp, o4.ri
mod = rp.mod

SALIDA = Path('C:/Users/keila/datos/rechequeo_4m')
REFERENCIA = o4.SALIDA / 'modelo_4m'
HP4M = json.loads((RAIZ / 'optuna_4meses' / 'hiperparametros.json').read_text())
HP = {k: HP4M[k] for k in o4.ESPACIO}
ARBOLES = int(HP4M['arboles'])
VARIANTES = ['peso1', 'ventana6', 'lag3', 'tendencia', 'deltas_todas']
VENTANAS6 = {'julio': ([201901, 201902, 201903, 201904, 201905], [201907]),
             'ago_sep': ([201901, 201902, 201903, 201904, 201905, 201906], [201908, 201909])}


def montos(columnas):
    return [c for c in columnas if c.startswith('m') or c.startswith(('Visa_m', 'Master_m'))]


def extra(variante, meses_df, x, index):
    """Columnas que agrega la variante para los clientes del mes x (solo meses <= x)."""
    if variante == 'lag3':
        ant = rp.mes_mas(x, -3)
        cols = [c for c in meses_df[x].columns if c not in mod.NO_VARIABLES]
        if ant in meses_df:
            a = meses_df[ant][cols].astype('float32').reindex(index)
        else:
            a = pd.DataFrame(np.nan, index=index, columns=cols, dtype='float32')
        return a.add_suffix('_lag3')
    if variante == 'tendencia':
        return ten.tendencia(meses_df, x).reindex(index)
    if variante == 'deltas_todas':
        cols = [c for c in meses_df[x].columns if c not in mod.NO_VARIABLES]
        resto = [c for c in cols if c not in montos(cols)]
        act = meses_df[x][resto].astype('float32')
        partes = []
        for k in (1, 2):
            ant = rp.mes_mas(x, -k)
            if ant in meses_df:
                a = meses_df[ant][resto].astype('float32').reindex(act.index)
            else:
                a = pd.DataFrame(np.nan, index=act.index, columns=resto, dtype='float32')
            partes.append((act - a).add_suffix(f'_delta{k}'))
        return pd.concat(partes, axis=1).reindex(index)
    return None


def leer(variante, train, meses, clases, rotas):
    """Como tanda_seis.leer_ventana('vigente', ...) (R1 y las 602 variables del 73) con el cambio de la variante."""
    hist = 4 if variante in ('lag3', 'tendencia') else 3              # meses hacia atrás que hacen falta
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(hist)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')
    peso = 1.0 if variante == 'peso1' else mod.PESO_BAJA2

    def armar(x):
        X = mod.armar_variables(meses_df, x)
        e = extra(variante, meses_df, x, X.index)
        return X if e is None else pd.concat([X, e], axis=1)

    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = armar(x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', peso, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    X_m = {}
    for m in meses:
        X = armar(m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m


def entrenar(variante, clases, rotas, salida, semillas=None):
    semillas = ts.SEMILLAS if semillas is None else semillas
    ventanas = VENTANAS6 if variante == 'ventana6' else ts.VENTANAS
    for ventana, (train, meses) in ventanas.items():
        if all((salida / f'semillas_{m}.npy').exists() for m in meses):
            continue
        t = time.perf_counter()
        X, y, w, nombres, X_m = leer(variante, train, meses, clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
        del X
        por = {m: [] for m in X_m}
        for s in semillas:
            p = mod.parametros_lgb(HP, s)
            assert p['objective'] == 'binary'
            mo = lgb.train(p, ds, num_boost_round=ARBOLES)
            for m, (ids, Xp) in X_m.items():
                por[m].append(mo.predict(Xp))
        salida.mkdir(parents=True, exist_ok=True)
        for m, (ids, Xp) in X_m.items():
            np.save(salida / f'semillas_{m}.npy', np.array(por[m]))
            pd.Series(ids).to_csv(salida / f'clientes_{m}.csv', index=False)
        print(f'{variante} {ventana} ({train[0]}-{train[-1]}): {time.perf_counter() - t:.0f} s, '
              f'{len(nombres)} variables', flush=True)


def control(clases, rotas):
    """La referencia (modelo 4m) corrida con ESTE script, semilla 100, tiene que reproducir la guardada."""
    carpeta = SALIDA / 'control_modelo_4m_s100'
    entrenar('referencia', clases, rotas, carpeta, semillas=[100])
    dif = 0.0
    for m in ts.MESES:
        ids_c, c = o4.leer_semillas(carpeta, m)
        ids_g, g = o4.leer_semillas(REFERENCIA, m)
        assert (ids_c == ids_g).all(), f'{m}: clientes distintos'
        dif = max(dif, float(np.abs(c[0] - g[0]).max()))
    print(f'CONTROL modelo 4m semilla 100: diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('El control no reproduce el modelo 4m guardado: se frena.')


def main():
    sys.stdout.reconfigure(encoding='utf-8')     # el log va a archivo: sin esto, la Δ rompe en Windows
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    print('Hiperparámetros del modelo 4m:', HP, 'árboles', ARBOLES, flush=True)
    control(clases, rotas)
    resultados = {}
    ruta = AQUI / 'resultado.json'
    if ruta.exists():
        resultados = json.loads(ruta.read_text(encoding='utf-8'))
    for v in VARIANTES:
        if v in resultados:
            continue
        entrenar(v, clases, rotas, SALIDA / v)
        resultados[v] = o4.informe(f'modelo 4m + {v}', SALIDA / v, REFERENCIA, clases)
        ruta.write_text(json.dumps(resultados, indent=1, ensure_ascii=False, default=float), encoding='utf-8')
        f = resultados[v]
        por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
        print(f'{v}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
              f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f}',
              flush=True)


if __name__ == '__main__':
    main()
