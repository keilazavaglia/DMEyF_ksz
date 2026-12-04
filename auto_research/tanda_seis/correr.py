"""Tanda de seis pruebas contra el VIGENTE (73 + R1), con la regla de 3 meses de 2019 (plan.md de esta carpeta).

  vigente  : el 73 con R1 (rotas -> mes anterior), como está hoy en el pipeline. Referencia de todo.
  sombra   : baseline (it. 0) + R1 + montos / mediana del mes  -> prueba 1: ensamble 50/50 de rangos con el vigente
  indicador: el 73 con R2 (R1 + columna 0/1 "esta variable fue reparada")             -> prueba 2
  ridge    : el 73 con las rotas imputadas por un Ridge en vez del mes anterior        -> prueba 3
  top95    : el 73 solo con las variables que suman el 95 % de la importancia (gain)  -> prueba 4
  reciente : el 73 + R1 con peso 0,8^antigüedad por mes de train (1; 0,8; 0,64; 0,512) -> prueba 5
  previo   : el 73 + R1 entrenado con la ventana un mes más vieja                       -> prueba 6: ensamble rodante 50/50

10 semillas (100-109). Julio: train 201902-05; agosto y septiembre: train 201903-06 (un solo modelo).
Octubre (201910) no se predice. Nada de esto toca el pipeline: solo escribe en C:/Users/keila/datos/tanda_seis
y en esta carpeta.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/tanda_seis/correr.py
(retoma donde quedó: lo que ya está guardado no se vuelve a entrenar)
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ.parent / 'exploratorio_2020' / 'rotas_reparar'))
import reparar as rp                                           # noqa: E402  (73, HP, R1/R2, detector)
import rotura_inducida as ri                                   # noqa: E402  (clases_2019)

sys.path.insert(0, str(RAIZ))
import evaluar as ev                                           # noqa: E402
from evaluar_tope import top_bajas                             # noqa: E402


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


BASE = cargar('base', RAIZ / 'baseline_ksz.py')                                 # sombra: variables
HP_BASE = json.loads((RAIZ / BASE.ARCHIVO_HIPERPARAMETROS).read_text())          # sombra: hiperparámetros
INFL = cargar('inflacion_a', RAIZ / 'inflacion' / 'a_mediana' / 'script.py')    # sombra: transformar_montos

SEMILLAS = list(range(100, 110))
SALIDA = Path('C:/Users/keila/datos/tanda_seis')
R1_GUARDADO = Path('C:/Users/keila/datos/rotas_r1')       # 73 + R1 con 5 semillas (100-104): control
VENTANAS = {'julio': ([201902, 201903, 201904, 201905], [201907]),
            'ago_sep': ([201903, 201904, 201905, 201906], [201908, 201909])}
ORDEN = ['vigente', 'sombra', 'indicador', 'ridge', 'top95', 'reciente', 'previo']
MESES = (201907, 201908, 201909)
MARGEN = 1.9e6
CORTE = 3900
DECAIMIENTO = 0.8          # prueba 5: peso por mes de train = 0,8 ^ (meses hasta el más nuevo)
CUBRE = 0.95               # prueba 4: variables que suman el 95 % de la importancia gain del vigente
ALFA_RIDGE = 1.0


# ---------------------------------------------------------------------------------------------------------
# Reparación con Ridge (prueba 3): en vez de copiar el mes anterior, cada rota de m se predice con un Ridge
# ajustado en m-1 (sano o ya reparado): y = la variable en m-1; X = las demás variables de m-1 (las que no
# están rotas en m) + la misma variable en m-2. Se aplica en m con X = las demás de m + la variable en m-1.
# Faltantes -> mediana del train del Ridge; variables estandarizadas; alfa = 1 fijo.
# ---------------------------------------------------------------------------------------------------------
def reparar_ridge(meses_df, rotas):
    hecho = {}
    for m in sorted(meses_df):
        lista = rotas.get(m, [])
        ant, ant2 = rp.mes_mas(m, -1), rp.mes_mas(m, -2)
        if not lista:
            continue
        if ant not in meses_df:                     # sin mes anterior en memoria: como R1 (vacío)
            for v in lista:
                meses_df[m][v] = np.nan
            continue
        df, prev = meses_df[m], meses_df[ant]
        otras = [c for c in df.columns if c not in rp.mod.NO_VARIABLES and c not in lista and c in prev.columns]
        for v in lista:
            X_fit = prev[otras].astype('float64').copy()
            X_fit['__propia'] = (meses_df[ant2][v].reindex(prev.index).astype('float64')
                                 if ant2 in meses_df else np.nan)
            y_fit = prev[v].astype('float64')
            ok = y_fit.notna()
            modelo = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True),
                                   StandardScaler(), Ridge(alpha=ALFA_RIDGE))
            modelo.fit(X_fit[ok].to_numpy(), y_fit[ok].to_numpy())
            X_ap = df[otras].astype('float64').copy()
            X_ap['__propia'] = prev[v].reindex(df.index).astype('float64')
            df[v] = modelo.predict(X_ap.to_numpy()).astype('float32')
        hecho[m] = lista
    return hecho


def leer_ventana(variante, train, meses, clases, rotas):
    """Matrices de train y de los meses a predecir para una variante (todo en memoria)."""
    mod = BASE if variante == 'sombra' else rp.mod
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())          # 201812 no existe: lag vacío
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    if variante == 'ridge':
        reparar_ridge(meses_df, rotas)
    else:
        rp.reparar(meses_df, rotas, 'R2' if variante == 'indicador' else 'R1')
    if variante == 'sombra':                         # como el pipeline: R1 antes de dividir por la mediana
        for x, df in meses_df.items():
            INFL.transformar_montos(df, x)
    X_tr, y_tr, w_tr = [], [], []
    for i, x in enumerate(train):
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w = np.where(cl.to_numpy() == 'BAJA+2', 1.0 if variante == 'sombra' else rp.mod.PESO_BAJA2, 1.0)
        if variante == 'reciente':
            w = w * DECAIMIENTO ** (len(train) - 1 - i)
        w_tr.append(w.astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    X_m = {}
    for m in meses:
        X = mod.armar_variables(meses_df, m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m


def ya_esta(variante, meses):
    return all((SALIDA / variante / f'semillas_{m}.npy').exists() for m in meses)


def entrenar(variante, ventana, clases, rotas):
    train, meses = VENTANAS[ventana]
    if variante == 'previo':                         # ventana un mes más vieja, mismos meses a predecir
        train = [rp.mes_mas(x, -1) for x in train]
    if ya_esta(variante, meses):
        return
    t = time.perf_counter()
    X, y, w, nombres, X_m = leer_ventana(variante, train, meses, clases, rotas)
    if variante == 'top95':
        imp = json.loads((AQUI / f'importancia_{ventana}.json').read_text(encoding='utf-8'))
        orden = sorted(imp, key=imp.get, reverse=True)
        acum = np.cumsum([imp[v] for v in orden]) / sum(imp.values())
        elegidas = set(orden[:int(np.searchsorted(acum, CUBRE)) + 1])
        cols = [i for i, v in enumerate(nombres) if v in elegidas]
        X, nombres = X[:, cols], [nombres[i] for i in cols]
        X_m = {m: (ids, Xp[:, cols]) for m, (ids, Xp) in X_m.items()}
        print(f'top95 {ventana}: {len(nombres)} variables', flush=True)
    if variante == 'sombra':
        hp, arboles, params_ds = HP_BASE, int(HP_BASE['num_arboles']), BASE.parametros_lgb
    else:
        hp, arboles, params_ds = rp.HP, rp.ARBOLES, rp.mod.parametros_lgb
    ds = rp.lgb.Dataset(X, label=y, weight=w, feature_name=nombres, free_raw_data=True,
                        params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}).construct()
    del X
    por_semilla = {m: [] for m in X_m}
    importancia = np.zeros(len(nombres))
    for s in SEMILLAS:
        mo = rp.lgb.train(params_ds(hp, s), ds, num_boost_round=arboles)
        importancia += mo.feature_importance('gain') / len(SEMILLAS)
        for m, (ids, Xp) in X_m.items():
            por_semilla[m].append(mo.predict(Xp))
    if variante == 'vigente':       # importancia del vigente en su propia ventana de train (para la prueba 4)
        (AQUI / f'importancia_{ventana}.json').write_text(
            json.dumps(dict(zip(nombres, importancia.tolist())), indent=0), encoding='utf-8')
    for m, (ids, Xp) in X_m.items():
        (SALIDA / variante).mkdir(parents=True, exist_ok=True)
        np.save(SALIDA / variante / f'semillas_{m}.npy', np.array(por_semilla[m]))
        pd.Series(ids).to_csv(SALIDA / variante / f'clientes_{m}.csv', index=False)
    print(f'{variante} {ventana}: {time.perf_counter() - t:.0f} s, {len(nombres)} variables', flush=True)


def control():
    """El vigente con las semillas 100-104 tiene que dar lo mismo que el R1 guardado (5 semillas)."""
    dif = 0.0
    for m, sub in ((201907, 'julio'), (201908, 'ago_sep'), (201909, 'ago_sep')):
        g = pd.read_csv(R1_GUARDADO / sub / f'pred_{m}.csv')
        p = pred('vigente', m, semillas=slice(0, 5))
        x = g.merge(p, on='numero_de_cliente', suffixes=('_g', ''))
        assert len(x) == len(g) == len(p)
        dif = max(dif, float((x['prob_g'] - x['prob']).abs().max()))
    print('Control: vigente (semillas 100-104) contra el R1 guardado, diferencia máxima', dif, flush=True)
    if dif > 1e-6:
        raise SystemExit('El control no reproduce el 73 + R1: se frena.')


def pred(variante, m, semillas=slice(None)):
    arr = np.load(SALIDA / variante / f'semillas_{m}.npy')[semillas]
    ids = pd.read_csv(SALIDA / variante / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def ensamble(a, b, m):
    """Promedio 50/50 de rangos (percentil dentro del mes) de dos modelos."""
    x = pred(a, m).merge(pred(b, m), on='numero_de_cliente', suffixes=('_a', '_b'))
    assert len(x) == len(pred(a, m))
    x['prob'] = 0.5 * x['prob_a'].rank(pct=True) + 0.5 * x['prob_b'].rank(pct=True)
    return x[['numero_de_cliente', 'prob']]


def gan_corte(p, clase):
    d = clase.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    return int(np.where(top == 'BAJA+2', 1_072_500, -27_500).sum())


def juzgar(nombre, prediccion, clases, decide=True):
    """prediccion(m) -> DataFrame (numero_de_cliente, prob). Contra el vigente con la regla de 3 meses."""
    fila = {'prueba': nombre}
    for m in MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        pn, pv = prediccion(m), pred('vigente', m)
        en, evv = ev.evaluar(pn, c), ev.evaluar(pv, c)
        fila[f'delta_{m}'] = en['ganancia_meseta'] - evv['ganancia_meseta']
        fila[f'delta_3900_{m}'] = gan_corte(pn, c) - gan_corte(pv, c)
        fila[f'delta_top5k_{m}'] = top_bajas(pn, c) - top_bajas(pv, c)
        fila[f'auc_{m}'] = en['auc']
        fila[f'auc_vigente_{m}'] = evv['auc']
    d = [fila[f'delta_{m}'] for m in MESES]
    fila['delta_media'] = float(np.mean(d))
    fila['delta_3900_media'] = float(np.mean([fila[f'delta_3900_{m}'] for m in MESES]))
    fila['delta_top5k_media'] = float(np.mean([fila[f'delta_top5k_{m}'] for m in MESES]))
    if not decide:
        fila['resultado'] = 'descriptivo (no decide)'
    elif all(x > 0 for x in d) and fila['delta_media'] >= MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'mantenido'
    elif abs(fila['delta_media']) < MARGEN and fila['delta_top5k_media'] >= -5:
        fila['resultado'] = 'empate'
    else:
        fila['resultado'] = 'descartado'
    return fila


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    print('Rotas detectadas:', {m: len(v) for m, v in rotas.items()}, flush=True)
    clases = ri.clases_2019()
    for variante in ORDEN:
        for ventana in VENTANAS:
            entrenar(variante, ventana, clases, rotas)
        if variante == 'vigente':
            control()
    res = {
        '1_ensamble_sombra': juzgar('1. ensamble vigente + sombra (50/50 rangos)',
                                    lambda m: ensamble('vigente', 'sombra', m), clases),
        '1b_sombra_sola': juzgar('sombra + R1 sola', lambda m: pred('sombra', m), clases, decide=False),
        '2_indicador': juzgar('2. indicador de reparada (R2)', lambda m: pred('indicador', m), clases),
        '3_ridge': juzgar('3. Ridge en vez de R1', lambda m: pred('ridge', m), clases),
        '4_top95': juzgar('4. variables del 95 % de la importancia', lambda m: pred('top95', m), clases),
        '5_reciente': juzgar('5. meses recientes con más peso (0,8)', lambda m: pred('reciente', m), clases),
        '6_rodante': juzgar('6. ensamble rodante (vigente + modelo del mes anterior)',
                            lambda m: ensamble('vigente', 'previo', m), clases),
        '6b_previo_solo': juzgar('modelo del mes anterior solo', lambda m: pred('previo', m), clases,
                                 decide=False),
    }
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(res, indent=1, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
