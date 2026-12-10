"""Percentil del mes AGREGADO al nominal, en 2020 (EXPLORATORIO, "off the record": no decide, informa).

Es la prueba 6 de auto_research/cinco_pruebas (commit 9ba8954; en 2019 jul/ago/sep empató, −0,14 M de meseta)
llevada a 2020 con el esquema de exploratorio_2020/recencia_maximos y rojo_limite_2020:
modelo 4m (hiperparámetros de auto_research/optuna_4meses, 275 árboles), R1, ventana móvil de 4 meses (m-5..m-2),
clase de train por presencia/oráculo, 10 semillas (100-109), predicción = promedio de las semillas.
Una sola modificación: + percentil del mes (0 a 1) de cada monto, calculado sobre el mes después de R1.
El monto nominal, sus lags y deltas quedan como están (602 + 73 columnas).

Referencia pareada (mismo código, misma receta, sin la columna nueva):
  202001-202004: ya guardada en C:/Users/keila/datos/optuna_largo/2020/modelo_4m_v4 (la de recencia y rojo/límite).
  202005-202007: se calcula acá con este mismo script, variante 'referencia'.
  Control: antes de todo se recalcula la referencia de 202004 y tiene que dar igual a la guardada (dif <= 1e-9);
  si no, se frena (el código no reproduce la referencia y la comparación no sería pareada).
Además se informa, solo como dato, la diferencia contra el S1 del almacén del pipeline (scores ya guardados,
solo lectura). Ese S1 NO es idéntico a esta receta (correlación 0,9988 en 202001), por eso no es el juez.

Medición: clase de cada mes del oráculo del ensayo (C:/Users/keila/datos/ensayo_2020/oraculo, 201911-202009,
= presencia en el crudo). Ganancia a corte fijo 4.100, máximo exacto de la curva y su N, % del máximo, AUC.
Regla fijada antes (plan.md): gana si la media de Δ a 4.100 es >= +2,7 M por mes y gana >= 5 de 7 meses.

Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/percentil_2020/correr.py
Retoma: lo que ya está guardado en C:/Users/keila/datos/percentil_2020 no se vuelve a entrenar.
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


cj = cargar('cj', PY / 'exploratorio_2020' / 'comparacion_jaqui' / 'correr_r1.py')   # clases por presencia
rep, mod = cj.rep, cj.mod                                                            # R1, historia, oráculo, el 73
HP4M = json.loads((PY / 'auto_research' / 'optuna_4meses' / 'hiperparametros.json').read_text())
HP = {k: HP4M[k] for k in ('num_leaves', 'learning_rate', 'min_data_in_leaf', 'feature_fraction', 'bagging_fraction')}
ARBOLES = int(HP4M['arboles'])                                                       # 275

REFERENCIA_GUARDADA = Path('C:/Users/keila/datos/optuna_largo/2020/modelo_4m_v4')    # 202001-202004
PIPELINE_S1 = Path('C:/Users/keila/datos/pipeline_0/store/scores/s1_principal')        # solo lectura, informativo
SALIDA = Path('C:/Users/keila/datos/percentil_2020')
MESES = [202001, 202002, 202003, 202004, 202005, 202006, 202007]
CONTROL = 202004
VENTANA = 4
GAN, COSTO, CORTE = 1_072_500, 27_500, 4100


def montos(columnas):
    """Misma regla que armar_variables del 73 (y cinco_pruebas.montos) para saber qué es un monto."""
    return [c for c in columnas if c.startswith('m') or c.startswith(('Visa_m', 'Master_m'))]


def predecir(m, rotas, pres, variante):
    """Como rojo_limite_2020.predecir; 'percentil' agrega el percentil del mes de cada monto (prueba 6)."""
    t0 = time.perf_counter()
    train = [rep.mes_mas(m, -k) for k in range(VENTANA + 1, 1, -1)]                 # m-5 .. m-2
    necesarios = sorted(x for x in {rep.mes_mas(x, -k) for x in train + [m] for k in range(3)}
                        if (rep.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente')
                for x in necesarios}
    rep.reparar(meses_df, rotas, 'R1')

    def armar(x):
        X = mod.armar_variables(meses_df, x)
        if variante == 'percentil':       # idéntico a cinco_pruebas.leer, variante 'percentil'
            df = meses_df[x]
            cols = montos([c for c in df.columns if c not in mod.NO_VARIABLES])
            pct = df[cols].astype('float64').rank(pct=True).astype('float32').add_suffix('_pct')
            X = pd.concat([X, pct.reindex(X.index)], axis=1)
        return X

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


def medir(m, pred, col='prob'):
    """Ganancia a 4.100, máximo exacto de la curva (y su N), % del máximo y AUC de BAJA+2."""
    clase = pd.read_parquet(rep.ORACULO / f'clase_{m}.parquet')
    d = clase.merge(pred, on='numero_de_cliente', how='left')
    assert len(d) == len(clase) == len(pred) and not d[col].isna().any(), f'{m}: clientes no coinciden'
    d = d.sort_values(col, ascending=False, kind='stable')
    es_b2 = d['clase_ternaria'].to_numpy() == 'BAJA+2'
    acum = np.cumsum(np.where(es_b2, GAN, -COSTO))
    i = int(np.argmax(acum))
    return {'mes': m, 'baja2': int(es_b2.sum()), 'ganancia_4100': int(acum[CORTE - 1]),
            'max_curva': int(acum[i]), 'n_max': i + 1, 'pct_del_max': round(100 * acum[CORTE - 1] / acum[i], 1),
            'auc': round(cj.auc(es_b2.astype(int), d[col].to_numpy()), 5)}


def generar(v, m, rotas, pres, tiempos):
    ruta = SALIDA / v / f'pred_{m}.csv'
    if ruta.exists():
        return pd.read_csv(ruta)
    (SALIDA / v).mkdir(parents=True, exist_ok=True)
    pred, nvars, seg = predecir(m, rotas, pres, v)
    pred.to_csv(ruta, index=False)
    tiempos[f'{v}_{m}'] = round(seg)
    (SALIDA / 'tiempos.json').write_text(json.dumps(tiempos, indent=1))
    print(f'{v} {m}: {nvars} variables, {seg / 60:.1f} min', flush=True)
    return pred


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert list(rep.SEMILLAS) == list(range(100, 110))
    rotas = rep.detectar_rotas(202009)          # igual que la referencia guardada (el detector es causal)
    pres = cj.clases_presencia()
    cj.verificar_presencia(pres)
    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta_t = SALIDA / 'tiempos.json'
    tiempos = json.loads(ruta_t.read_text()) if ruta_t.exists() else {}

    # 1) Control: este código reproduce la referencia guardada de 202004.
    p = generar('referencia', CONTROL, rotas, pres, tiempos)
    g = pd.read_csv(REFERENCIA_GUARDADA / f'pred_{CONTROL}.csv')
    x = g.merge(p, on='numero_de_cliente', suffixes=('_g', '_c'))
    dif = float((x['prob_g'] - x['prob_c']).abs().max())
    print(f'CONTROL {CONTROL}: diferencia máxima contra la referencia guardada = {dif:.2e}', flush=True)
    if len(x) != len(g) or len(x) != len(p) or dif > 1e-9:
        raise SystemExit('El control no reproduce la referencia: se frena todo.')

    # 2) Percentil, 7 meses.  3) Referencia que falta (202005-07).
    for m in MESES:
        generar('percentil', m, rotas, pres, tiempos)
    for m in MESES:
        if m > CONTROL:
            generar('referencia', m, rotas, pres, tiempos)

    # 4) Tabla.
    filas = []
    for m in MESES:
        ref = pd.read_csv((REFERENCIA_GUARDADA if m <= CONTROL else SALIDA / 'referencia') / f'pred_{m}.csv')
        r, v = medir(m, ref), medir(m, pd.read_csv(SALIDA / 'percentil' / f'pred_{m}.csv'))
        s1 = pd.read_parquet(PIPELINE_S1 / f'{m}.parquet')[['numero_de_cliente', 'score']]
        s1 = medir(m, s1, col='score')
        filas.append({'mes': m, 'baja2': r['baja2'],
                      'ref_4100_M': r['ganancia_4100'] / 1e6, 'pct_4100_M': v['ganancia_4100'] / 1e6,
                      'delta_M': (v['ganancia_4100'] - r['ganancia_4100']) / 1e6,
                      'ref_pct_max': r['pct_del_max'], 'pct_pct_max': v['pct_del_max'],
                      'ref_max_M': r['max_curva'] / 1e6, 'pct_max_M': v['max_curva'] / 1e6,
                      'ref_n_max': r['n_max'], 'pct_n_max': v['n_max'],
                      'ref_auc': r['auc'], 'pct_auc': v['auc'],
                      's1_pipeline_4100_M': s1['ganancia_4100'] / 1e6,
                      'delta_vs_s1_pipeline_M': (v['ganancia_4100'] - s1['ganancia_4100']) / 1e6,
                      'min_percentil': round(tiempos.get(f'percentil_{m}', float('nan')) / 60, 1)})
    t = pd.DataFrame(filas)
    t.to_csv(AQUI / 'resultados.csv', index=False)
    pd.set_option('display.width', 250)
    print(t.round(2).to_string(index=False), flush=True)
    media, gana = t['delta_M'].mean(), int((t['delta_M'] > 0).sum())
    veredicto = 'GANA' if media >= 2.7 and gana >= 5 else 'no gana'
    print(f'Percentil 2020: media {media:+.2f} M por mes a 4.100, gana {gana} de 7 -> {veredicto}', flush=True)
    (AQUI / 'resultado.json').write_text(json.dumps({'media_M': media, 'gana_meses': gana, 'veredicto': veredicto,
                                                     'filas': filas, 'tiempos_s': tiempos},
                                                    indent=1, default=float), encoding='utf-8')


if __name__ == '__main__':
    main()
