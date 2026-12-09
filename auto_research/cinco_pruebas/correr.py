"""Cinco pedidos de KSZ contra el modelo 4m + R1 (plan y regla en plan.md, fijados y commiteados antes de correr).

Cada variante cambia UNA cosa contra el modelo 4m (predicciones guardadas en datos/optuna_4meses/modelo_4m):
  dolares     : montos del mes x divididos por el dólar blue del último día de x (después de R1, antes de
                lags y deltas)
  reciente08  : peso de cada fila × 0,8^(meses hasta el más nuevo de la ventana)
  reciente09  : ídem con 0,9
  canaritos1  : solo las variables por encima del ~84 % de los canaritos (2 de 3 semillas)
  canaritos2  : solo las variables por encima del MEJOR canarito (2 de 3 semillas)
  rf          : solo las variables que el RF dice útiles (importancia por permutación)
  dart        : boosting dart, drop_rate 0,1, skip_drop 0,5, 550 árboles
  percentil   : + percentil del mes (0 a 1) de cada monto, sin sacar el nominal (prueba 6, pedido de KSZ)
  deltalog    : + delta en log con signo (1 y 2 meses) de cada monto, sin sacar el relativo (prueba 7)
  optuna10    : hiperparámetros de una búsqueda de 10 dimensiones (5 del 4m + λ1, λ2, min_gain,
                min_sum_hessian, max_delta_step)
Juez de siempre (julio, agosto, septiembre 2019; 10 semillas pareadas) con optuna_4meses.correr.informe.
Corre todo en serie y retoma: lo que ya está guardado no se vuelve a entrenar.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/cinco_pruebas/correr.py [variantes...]
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import optuna
import pandas as pd
from sklearn.metrics import roc_auc_score

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


o4 = cargar('optuna_4m', RAIZ / 'optuna_4meses' / 'correr.py')     # informe, leer_semillas, DSP, búsqueda
ts, rp, ri, ev = o4.ts, o4.rp, o4.ri, o4.ev
mod = rp.mod

SALIDA = Path('C:/Users/keila/datos/cinco_pruebas')
REFERENCIA = o4.SALIDA / 'modelo_4m'
HP4M = json.loads((RAIZ / 'optuna_4meses' / 'hiperparametros.json').read_text())
HP = {k: HP4M[k] for k in o4.ESPACIO}
ARBOLES = int(HP4M['arboles'])
ORDEN = ['dolares', 'reciente08', 'reciente09', 'canaritos1', 'canaritos2', 'rf', 'dart', 'optuna10', 'percentil', 'deltalog']

# Dólar blue (venta), valor del último día de cada mes (Bluelytics). Pedido de KSZ: blue, no el oficial. Ver plan.md.
TC = pd.read_csv(AQUI / 'cotizacion_2019.csv').set_index('mes')['blue_fin'].to_dict()


def montos(columnas):
    """Misma regla que armar_variables del 73 (y el pipeline) para saber qué es un monto."""
    return [c for c in columnas if c.startswith('m') or c.startswith(('Visa_m', 'Master_m'))]


# ----------------------------------------------------------------------------------------------- datos

def leer(variante, train, meses, clases, rotas, columnas=None):
    """Como rechequeo_4m.leer (R1 + las 602 variables del 73) con el cambio de la variante.
    columnas: si se da, solo esas variables (selecciones de canaritos y RF)."""
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(3)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')
    if variante == 'dolares':
        for x, df in meses_df.items():
            cols = montos([c for c in df.columns if c not in mod.NO_VARIABLES])
            df[cols] = df[cols].astype('float64') / TC[x]
    factor = {'reciente08': 0.8, 'reciente09': 0.9}.get(variante)

    def armar(x):
        X = mod.armar_variables(meses_df, x)
        if variante == 'percentil':     # prueba 6: + percentil del mes de cada monto (el nominal se queda)
            df = meses_df[x]
            cols = montos([c for c in df.columns if c not in mod.NO_VARIABLES])
            pct = df[cols].astype('float64').rank(pct=True).astype('float32').add_suffix('_pct')
            X = pd.concat([X, pct.reindex(X.index)], axis=1)
        if variante == 'deltalog':      # prueba 7: + delta en log de los montos (el delta relativo se queda)
            df = meses_df[x]
            cols = montos([c for c in df.columns if c not in mod.NO_VARIABLES])
            slog = lambda d: np.sign(d) * np.log1p(np.abs(d))      # log con signo: sirve para 0 y negativos
            act = slog(df[cols].astype('float64'))
            partes = []
            for k in (1, 2):
                ant = rp.mes_mas(x, -k)
                a = (slog(meses_df[ant][cols].astype('float64')).reindex(act.index) if ant in meses_df
                     else pd.DataFrame(np.nan, index=act.index, columns=cols))
                partes.append((act - a).astype('float32').add_suffix(f'_dlog{k}'))
            X = pd.concat([X] + [q.reindex(X.index) for q in partes], axis=1)
        return X if columnas is None else X[columnas]

    X_tr, y_tr, w_tr = [], [], []
    for i, x in enumerate(train):
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = armar(x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w = np.where(cl.to_numpy() == 'BAJA+2', mod.PESO_BAJA2, 1.0)
        if factor is not None:
            w = w * factor ** (len(train) - 1 - i)          # el mes más nuevo pesa 1
        w_tr.append(w.astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    X_m = {}
    for m in meses:
        X = armar(m)
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m


def parametros(hp, semilla, extra=None):
    p = mod.parametros_lgb(hp, semilla)
    if extra:
        p.update(extra)
    assert p['objective'] == 'binary'      # cross_entropy/lambdarank apagarían pos/neg_bagging
    return p


def entrenar(variante, clases, rotas, salida, hp=None, arboles=None, extra=None, columnas=None, semillas=None):
    """Un modelo por ventana del juez, una predicción por semilla (semillas_<m>.npy)."""
    hp = HP if hp is None else hp
    arboles = ARBOLES if arboles is None else arboles
    semillas = ts.SEMILLAS if semillas is None else semillas
    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((salida / f'semillas_{m}.npy').exists() for m in meses):
            continue
        t = time.perf_counter()
        cols = None if columnas is None else columnas[ventana]
        X, y, w, nombres, X_m = leer(variante, train, meses, clases, rotas, cols)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
        del X
        por = {m: [] for m in X_m}
        for s in semillas:
            mo = lgb.train(parametros(hp, s, extra), ds, num_boost_round=arboles)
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


# ------------------------------------------------------------------------------------------ canaritos

N_CANARITOS = 120                      # 20 % de las 602 variables
SEMILLAS_SEL = [200, 201, 202]


def seleccion_canaritos(clases, rotas):
    """Para cada ventana del juez, solo con su train: 602 variables + 120 canaritos (ruido uniforme), modelo 4m,
    3 semillas. Puesto por gain (1 = la mejor). Guarda, por ventana, las variables que quedan con cada corte."""
    ruta = AQUI / 'seleccion_canaritos.json'
    if ruta.exists():
        return json.loads(ruta.read_text(encoding='utf-8'))
    sel = {}
    for ventana, (train, meses) in ts.VENTANAS.items():
        t = time.perf_counter()
        X, y, w, nombres, _ = leer('referencia', train, [], clases, rotas)
        canaritos = [f'canarito_{i}' for i in range(N_CANARITOS)]
        votos1 = pd.Series(0, index=nombres)
        votos2 = pd.Series(0, index=nombres)
        detalle = []
        for s in SEMILLAS_SEL:
            rng = np.random.default_rng(s)
            Xc = np.hstack([X, rng.random((len(X), N_CANARITOS), dtype=np.float32)])
            ds = lgb.Dataset(Xc, label=y, weight=w, feature_name=nombres + canaritos, params=o4.DSP).construct()
            del Xc
            mo = lgb.train(parametros(HP, s), ds, num_boost_round=ARBOLES)
            imp = pd.Series(mo.feature_importance('gain'), index=nombres + canaritos)
            puesto = imp.rank(ascending=False, method='average')
            pc = puesto[canaritos]
            corte1 = pc.mean() - pc.std()       # mejor que ~84 % de los canaritos
            corte2 = pc.min()                    # mejor que el mejor canarito
            reales = puesto[nombres]
            ok = imp[nombres] > 0
            votos1 += ((reales < corte1) & ok).astype(int)
            votos2 += ((reales < corte2) & ok).astype(int)
            detalle.append({'semilla': s, 'corte1': float(corte1), 'corte2': float(corte2),
                            'n1': int(((reales < corte1) & ok).sum()), 'n2': int(((reales < corte2) & ok).sum())})
        sel[ventana] = {'canaritos1': [c for c in nombres if votos1[c] >= 2],
                        'canaritos2': [c for c in nombres if votos2[c] >= 2], 'detalle': detalle}
        print(f'canaritos {ventana}: {len(sel[ventana]["canaritos1"])} y {len(sel[ventana]["canaritos2"])} '
              f'variables ({time.perf_counter() - t:.0f} s) {detalle}', flush=True)
    ruta.write_text(json.dumps(sel, indent=1, ensure_ascii=False), encoding='utf-8')
    return sel


# ------------------------------------------------------------------------------------------------- RF

def seleccion_rf(clases, rotas):
    """Para cada ventana: RF (LightGBM boosting=rf) con los 3 primeros meses del train; importancia por
    permutación en el 4.º mes (30.000 clientes al azar + todas las positivas), 2 repeticiones. Quedan las
    variables cuya permutación baja el AUC (media > 0)."""
    ruta = AQUI / 'seleccion_rf.json'
    if ruta.exists():
        return json.loads(ruta.read_text(encoding='utf-8'))
    sel = {}
    for ventana, (train, meses) in ts.VENTANAS.items():
        t = time.perf_counter()
        X, y, w, nombres, X_m = leer('referencia', train[:3], [train[3]], clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP).construct()
        del X
        p = {'objective': 'binary', 'boosting': 'rf', 'verbosity': -1, 'seed': 300, 'deterministic': True,
             'force_col_wise': True, 'num_leaves': 255, 'min_data_in_leaf': 100, 'feature_fraction_bynode': 0.2,
             'bagging_freq': 1, 'bagging_fraction': 0.632,     # rf exige bagging_fraction < 1 (con pos/neg manda el balanceado)
             'pos_bagging_fraction': 0.632, 'neg_bagging_fraction': 0.0632}
        rf = lgb.train(p, ds, num_boost_round=300)
        ids, Xv = X_m[train[3]]
        cl = clases[clases.foto_mes == train[3]].set_index('numero_de_cliente')['clase_ternaria'].reindex(ids)
        yv = cl.isin(mod.CLASES_POSITIVAS).to_numpy()
        rng = np.random.default_rng(301)
        filas = np.concatenate([np.flatnonzero(yv), rng.choice(np.flatnonzero(~yv), 30000, replace=False)])
        Xv, yv = Xv[filas].copy(), yv[filas]
        base = roc_auc_score(yv, rf.predict(Xv))
        caida = np.zeros(len(nombres))
        for j in range(len(nombres)):
            orig = Xv[:, j].copy()
            for r in range(2):
                Xv[:, j] = orig[rng.permutation(len(orig))]
                caida[j] += (base - roc_auc_score(yv, rf.predict(Xv))) / 2
            Xv[:, j] = orig
        imp = pd.Series(caida, index=nombres)
        sel[ventana] = {'rf': [c for c in nombres if imp[c] > 0], 'auc_base': float(base),
                        'top20': imp.sort_values(ascending=False).head(20).round(5).to_dict()}
        print(f'RF {ventana}: AUC {base:.4f}, quedan {len(sel[ventana]["rf"])} variables '
              f'({time.perf_counter() - t:.0f} s)', flush=True)
    ruta.write_text(json.dumps(sel, indent=1, ensure_ascii=False), encoding='utf-8')
    return sel


# --------------------------------------------------------------------------------------------- Optuna

NUEVOS = {'lambda_l1': (1e-3, 100.0), 'lambda_l2': (1e-3, 100.0), 'min_gain_to_split': (0.0, 2.0),
          'min_sum_hessian_in_leaf': (1e-3, 100.0)}
INTENTOS10 = 100


def hp10_de(params):
    """Separa los 5 del 4m y los extra (los que van a parametros(..., extra))."""
    hp = {k: (int(params[k]) if o4.ESPACIO[k][2] == 'int' else float(params[k])) for k in o4.ESPACIO}
    extra = {k: float(params[k]) for k in NUEVOS}
    extra['max_delta_step'] = float(params['max_delta_step']) if params['usar_max_delta'] else 0.0
    return hp, extra


def optuna10(clases, rotas):
    """Búsqueda de 10 dimensiones (plan.md, 2a), re-medición de los 5 mejores con 5 semillas. Devuelve hp, extra,
    árboles del elegido."""
    ruta_el = AQUI / 'optuna10_elegido.json'
    if ruta_el.exists():
        el = json.loads(ruta_el.read_text())
        return el['hp'], el['extra'], el['arboles']
    dtrain, dvalid, ids_va, X_va, clase_va = o4.datos_busqueda(clases, rotas)
    ruta = AQUI / 'optuna10_trials.csv'
    t0 = time.perf_counter()

    def objetivo(trial):
        params = {}
        for nombre, (lo, hi, tipo, log) in o4.ESPACIO.items():
            params[nombre] = (trial.suggest_int(nombre, lo, hi, log=log) if tipo == 'int'
                              else trial.suggest_float(nombre, lo, hi, log=log))
        params['lambda_l1'] = trial.suggest_float('lambda_l1', *NUEVOS['lambda_l1'], log=True)
        params['lambda_l2'] = trial.suggest_float('lambda_l2', *NUEVOS['lambda_l2'], log=True)
        params['min_gain_to_split'] = trial.suggest_float('min_gain_to_split', *NUEVOS['min_gain_to_split'])
        params['min_sum_hessian_in_leaf'] = trial.suggest_float('min_sum_hessian_in_leaf',
                                                                *NUEVOS['min_sum_hessian_in_leaf'], log=True)
        params['usar_max_delta'] = trial.suggest_categorical('usar_max_delta', [False, True])
        if params['usar_max_delta']:
            params['max_delta_step'] = trial.suggest_float('max_delta_step', 0.1, 5.0, log=True)
        hp, extra = hp10_de(params)
        t = time.perf_counter()
        modelo = lgb.train(parametros(hp, 17, extra), dtrain, num_boost_round=3000, valid_sets=[dvalid],
                           callbacks=[lgb.early_stopping(100, verbose=False)])
        trial.set_user_attr('best_iteration', modelo.best_iteration)
        trial.set_user_attr('auc', modelo.best_score['valid_0']['auc'])
        prob = modelo.predict(X_va, num_iteration=modelo.best_iteration)
        res = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids_va, 'prob': prob}), clase_va)
        print(f'intento {trial.number}: {hp} {extra} árboles {modelo.best_iteration} -> meseta '
              f'{res["ganancia_meseta"] / 1e6:.1f} M ({time.perf_counter() - t:.0f} s)', flush=True)
        return res['ganancia_meseta']

    def guardar(estudio, trial):
        estudio.trials_dataframe().to_csv(ruta, index=False)

    estudio = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=12345))
    # Punto de partida: el modelo 4m con las nuevas en (casi) su valor por defecto.
    estudio.enqueue_trial({**HP, 'lambda_l1': 1e-3, 'lambda_l2': 1e-3, 'min_gain_to_split': 0.0,
                           'min_sum_hessian_in_leaf': 1e-3, 'usar_max_delta': False})
    estudio.optimize(objetivo, n_trials=INTENTOS10, callbacks=[guardar])
    trials = estudio.trials_dataframe()
    print(f'optuna10 buscar: {time.perf_counter() - t0:.0f} s', flush=True)

    filas = []
    for _, f in trials.sort_values('value', ascending=False).head(o4.TOP).iterrows():
        params = {k.removeprefix('params_'): v for k, v in f.items() if k.startswith('params_')}
        params['usar_max_delta'] = bool(params['usar_max_delta'])
        hp, extra = hp10_de(params)
        arboles = int(f['user_attrs_best_iteration'])
        prob = np.zeros(len(ids_va))
        for s in o4.SEMILLAS_REMEDIR:
            prob += lgb.train(parametros(hp, s, extra), dtrain, num_boost_round=arboles).predict(X_va)
        prob /= len(o4.SEMILLAS_REMEDIR)
        res = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids_va, 'prob': prob}), clase_va)
        filas.append({'intento': int(f['number']), 'hp': hp, 'extra': extra, 'arboles': arboles,
                      'meseta_1semilla': float(f['value']), 'meseta_5semillas': float(res['ganancia_meseta'])})
        print('remedir:', filas[-1], flush=True)
    (AQUI / 'optuna10_remedicion.json').write_text(json.dumps(filas, indent=1), encoding='utf-8')
    el = max(filas, key=lambda r: r['meseta_5semillas'])
    ruta_el.write_text(json.dumps(el, indent=1), encoding='utf-8')
    return el['hp'], el['extra'], el['arboles']


# ----------------------------------------------------------------------------------------------- main

def correr_variante(v, clases, rotas):
    salida = SALIDA / v
    t = time.perf_counter()
    if v in ('dolares', 'reciente08', 'reciente09', 'percentil', 'deltalog'):
        entrenar(v, clases, rotas, salida)
    elif v in ('canaritos1', 'canaritos2'):
        sel = seleccion_canaritos(clases, rotas)
        entrenar(v, clases, rotas, salida, columnas={k: sel[k][v] for k in ts.VENTANAS})
    elif v == 'rf':
        sel = seleccion_rf(clases, rotas)
        entrenar(v, clases, rotas, salida, columnas={k: sel[k]['rf'] for k in ts.VENTANAS})
    elif v == 'dart':
        entrenar(v, clases, rotas, salida, arboles=2 * ARBOLES,
                 extra={'boosting': 'dart', 'drop_rate': 0.1, 'skip_drop': 0.5})
    elif v == 'optuna10':
        hp, extra, arboles = optuna10(clases, rotas)
        entrenar(v, clases, rotas, salida, hp=hp, arboles=arboles, extra=extra)
    return time.perf_counter() - t


def main():
    sys.stdout.reconfigure(encoding='utf-8')     # el log va a archivo: sin esto, la Δ rompe en Windows
    variantes = sys.argv[1:] or ORDEN
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    print('Hiperparámetros del modelo 4m:', HP, 'árboles', ARBOLES, flush=True)
    control(clases, rotas)
    ruta = AQUI / 'resultado.json'
    resultados = json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else {}
    for v in variantes:
        if v in resultados:
            continue
        seg = correr_variante(v, clases, rotas)
        resultados[v] = o4.informe(f'modelo 4m + {v}', SALIDA / v, REFERENCIA, clases)
        resultados[v]['segundos'] = round(seg)
        ruta.write_text(json.dumps(resultados, indent=1, ensure_ascii=False, default=float), encoding='utf-8')
        f = resultados[v]
        por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
        print(f'{v}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
              f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f} '
              f'| {seg / 60:.0f} min', flush=True)


if __name__ == '__main__':
    main()
