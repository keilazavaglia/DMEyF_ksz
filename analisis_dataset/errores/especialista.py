"""Prueba aparte: un modelo ESPECIALISTA para los clientes "activos estables", donde están las perdidas lejos.

Pregunta: un modelo entrenado solo con ese tipo de clientes, ¿separa mejor a las BAJA+2 de ese grupo que el
modelo general (69)? ¿Recupera bajas que el 69 deja afuera, de forma rentable?

Diseño (fijado ANTES de correr):
- Segmento S (regla observable, sin usar la clase ni el ranking del 69):
    ctrx_quarter >= 30  y  ctrx_quarter >= 0,8 × ctrx_quarter de m-2  (activo y sin caída previa).
  Es la descripción de las perdidas lejos: 73 % tienen >= 30 movimientos y 74 % no tienen caída previa.
- Especialista: la MISMA receta del 69 (variables, hiperparámetros, 568 árboles, r = 0,1, peso 2 a BAJA+2,
  semillas 100-104, train 201903-06) con UNA sola diferencia: entrena solo con las filas de S.
- Comparación dentro de S en 201908 y 201909 (deciden); 201910 confirma una vez.
  (a) AUC dentro de S: especialista contra 69.
  (b) Ganancia incremental: al envío del 69 (sus 3.921 primeros) se le agregan los k mejores de S que el 69
      no mandó, ordenados por el especialista; se toma el mejor k (0 a 5.000). Lo mismo ordenando por el 69
      (referencia). Si el mejor k es 0, agregar no conviene.
- Regla: el especialista SIRVE si en 201908 y 201909 (i) su AUC en S supera al del 69 en >= 0,01 y
  (ii) su ganancia incremental supera a la de la referencia, con promedio >= 2,3 M. Se confirma si en 201910
  la ganancia incremental también supera a la referencia.

Uso (desde py):  .venv/Scripts/python.exe analisis_dataset/errores/especialista.py
"""
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import errores as E                     # noqa: E402
sys.path.insert(0, str(E.AR))
import vigente as v69                   # noqa: E402

HILOS = 6
MESES_EVAL = [201908, 201909, 201910]
GAN, COSTO = 1_072_500, 27_500
K_MAX = 5000


def en_segmento(X):
    c, c2 = X['ctrx_quarter'], X['ctrx_quarter_lag2']
    return ((c >= 30) & c2.notna() & (c >= 0.8 * c2)).to_numpy()


def auc(y, s):
    r = pd.Series(s).rank(method='average').to_numpy()
    p = int(y.sum()); n = len(y) - p
    return float((r[y == 1].sum() - p * (p + 1) / 2) / (p * n))


def mejor_agregado(y_orden):
    """Ganancia de agregar los k primeros (k = 0..K_MAX) de una lista ordenada; devuelve (mejor ganancia, k)."""
    curva = np.concatenate([[0], np.cumsum(np.where(y_orden[:K_MAX] == 1, GAN, -COSTO))])
    k = int(np.argmax(curva))
    return float(curva[k]), k


def main():
    hp = json.loads((E.AR / v69.ARCHIVO_HIPERPARAMETROS).read_text())
    meses_df = v69.leer_meses(E.AR / 'datos_final', v69.meses_necesarios(v69.MESES_TRAIN + MESES_EVAL))

    X_tr, y_tr, w_tr = [], [], []
    for m in v69.MESES_TRAIN:
        X = v69.armar_variables(meses_df, m)
        clase = meses_df[m]['clase_ternaria']
        s = en_segmento(X)
        print(f'train {m}: {len(X):,} clientes, en S {s.sum():,} ({100 * s.mean():.0f} %), '
              f'BAJA+2 en S {int(((clase == "BAJA+2").to_numpy() & s).sum())} de {int((clase == "BAJA+2").sum())}')
        X_tr.append(X[s]); c = clase[s]
        y_tr.append(c.isin(v69.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(c.to_numpy() == 'BAJA+2', v69.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr); y_tr = pd.concat(y_tr)
    nombres = list(X_tr.columns)
    dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=y_tr.to_numpy(), weight=np.concatenate(w_tr),
                         feature_name=nombres, params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                         free_raw_data=True).construct()
    print(f'Especialista: {len(y_tr):,} filas de train, {int(y_tr.sum())} positivas')
    del X_tr

    X_ev = {m: v69.armar_variables(meses_df, m) for m in MESES_EVAL}
    pred = {m: np.zeros(len(X_ev[m])) for m in MESES_EVAL}
    for i in range(v69.N_SEMILLAS):
        t0 = time.perf_counter()
        p = v69.parametros_lgb(hp, v69.SEMILLA_BASE + i); p['num_threads'] = HILOS
        modelo = lgb.train(p, dtrain, num_boost_round=int(hp['num_arboles']))
        for m in MESES_EVAL:
            pred[m] += modelo.predict(X_ev[m][nombres].to_numpy(np.float32)) / v69.N_SEMILLAS
        print(f'semilla {v69.SEMILLA_BASE + i}: {time.perf_counter() - t0:.0f} s', flush=True)

    filas = []
    for m in MESES_EVAL:
        ruta_pred, ruta_clase = E.FUENTES[m]
        df = pd.DataFrame({'numero_de_cliente': X_ev[m].index, 'esp': pred[m], 'S': en_segmento(X_ev[m])})
        df = df.merge(pd.read_csv(ruta_pred), on='numero_de_cliente').merge(pd.read_parquet(ruta_clase),
                                                                           on='numero_de_cliente')
        df['puesto69'] = df['prob'].rank(ascending=False, method='first')
        df['y'] = (df['clase_ternaria'] == 'BAJA+2').astype(int)
        enviado = df['puesto69'] <= E.N_CORTE
        S = df[df['S']]
        resto = df[df['S'] & ~enviado]                     # en S y el 69 no los manda
        g_esp, k_esp = mejor_agregado(resto.sort_values('esp', ascending=False)['y'].to_numpy())
        g_69, k_69 = mejor_agregado(resto.sort_values('prob', ascending=False)['y'].to_numpy())
        top1000 = lambda col: int(resto.sort_values(col, ascending=False)['y'].head(1000).sum())  # noqa: E731
        filas.append({
            'mes': m, 'clientes en S': len(S), '% de la cartera': round(100 * len(S) / len(df), 1),
            'BAJA+2 en S': int(S['y'].sum()), 'de ellas ya enviadas por el 69': int(S.loc[enviado[S.index], 'y'].sum()),
            'BAJA+2 en S no enviadas': int(resto['y'].sum()),
            'AUC 69 en S': round(auc(S['y'].to_numpy(), S['prob'].to_numpy()), 4),
            'AUC especialista en S': round(auc(S['y'].to_numpy(), S['esp'].to_numpy()), 4),
            'BAJA+2 en top 1000 no enviados (69)': top1000('prob'),
            'BAJA+2 en top 1000 no enviados (esp.)': top1000('esp'),
            'ganancia agregada 69 (M)': round(g_69 / 1e6, 2), 'k 69': k_69,
            'ganancia agregada especialista (M)': round(g_esp / 1e6, 2), 'k esp.': k_esp,
        })
    res = pd.DataFrame(filas).set_index('mes').T
    res.to_csv(AQUI / 'especialista_resultados.csv')
    print(res.to_string())

    dec = res[[201908, 201909]]
    auc_ok = all(dec.loc['AUC especialista en S'] - dec.loc['AUC 69 en S'] >= 0.01)
    dif = dec.loc['ganancia agregada especialista (M)'] - dec.loc['ganancia agregada 69 (M)']
    gan_ok = all(dif > 0) and dif.mean() >= 2.3
    conf = res.loc['ganancia agregada especialista (M)', 201910] > res.loc['ganancia agregada 69 (M)', 201910]
    print(f'Regla: AUC ok = {auc_ok}; ganancia ok = {gan_ok} (dif por mes {dif.to_dict()}); '
          f'SIRVE = {auc_ok and gan_ok}; 201910 confirma = {conf}')


if __name__ == '__main__':
    main()
