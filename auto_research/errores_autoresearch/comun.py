"""Infraestructura común del auto-research de errores (plan y reglas en PROMPT.md, fijados antes de correr).

Receta base = modelo 4m + R1 (la del pipeline): 602 variables del 73 (originales + lag 1 y 2 + deltas relativos
de montos), R1, hiperparámetros de optuna_4meses/hiperparametros.json, 275 árboles, peso 2 a BAJA+2, positivas
BAJA+1 y BAJA+2, undersampling r = 0,1 por árbol, 10 semillas (100-109).
Ventana MÓVIL: para predecir el mes m se entrena con m-5 .. m-2 (4 meses, la clase de m-2 ya se conoce).

Una "variante" es la base + una lista de componentes (cada hipótesis mantenida suma un componente). Un
componente puede: agregar columnas (extra), cambiar pesos de entrenamiento (peso) y pedir más historia.
Todo lo que se entrena se guarda en C:/Users/keila/datos/errores_autoresearch (fuera de OneDrive y del repo).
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


o4 = cargar('optuna_4m', RAIZ / 'optuna_4meses' / 'correr.py')   # informe, leer_semillas, DSP
ts, rp, ri, ev = o4.ts, o4.rp, o4.ri, o4.ev
mod = rp.mod

HP4M = json.loads((RAIZ / 'optuna_4meses' / 'hiperparametros.json').read_text())
HP = {k: HP4M[k] for k in o4.ESPACIO}
ARBOLES = int(HP4M['arboles'])                                   # 275
SEMILLAS = list(range(100, 110))
DATOS = Path('C:/Users/keila/datos/errores_autoresearch')
REF_GUARDADA = o4.SALIDA / 'modelo_4m'                           # modelo 4m del juez de siempre (control)

MESES_ESTUDIO = (201906, 201907)          # errores reales (cada uno con su 4m)
MESES_ROTACION = (201903, 201904, 201905)  # errores por rotación de clientes (ventana 201902-05)
MESES_DECIDEN = (201908, 201909)
MES_CONFIRMA = 201910                      # una sola vez, al final
MESES_EXTRA = (201911, 201912)             # exploratorio (clase por presencia con 2020)
MARGEN = 3.29e6 / np.sqrt(2)               # ruido de especificación 2σ = 3,29 M por mes -> 2 meses: 2,33 M
CORTE_LISTA = 4100                         # la lista del pipeline (N fijo con el 4m)
HIST_MAX = 7                               # meses hacia atrás que se leen (m, m-1, ..., m-6)


def ventana(m):
    return [rp.mes_mas(m, -j) for j in range(5, 1, -1)]          # m-5 .. m-2


_CLASES = None


def clases():
    """Clase por presencia con 201901-202002 (como clases_2019, que usa 201901-201911): hay clase hasta 201912.
    Se verifica que coincide con clases_2019 en los meses que tienen las dos."""
    global _CLASES
    if _CLASES is None:
        meses = [201901 + i for i in range(12)] + [202001, 202002]
        pres = pd.concat([pd.read_parquet(rp.HISTORIA / f'{m}.parquet', columns=['numero_de_cliente', 'foto_mes'])
                          for m in meses])
        pres['clase_ternaria'] = ri.prep.calcular_clase(pres)
        c = pres.dropna(subset=['clase_ternaria']).reset_index(drop=True)
        viejo = ri.clases_2019()
        x = viejo.merge(c, on=['numero_de_cliente', 'foto_mes'], suffixes=('_v', ''))
        assert len(x) == len(viejo) and (x['clase_ternaria_v'] == x['clase_ternaria']).all(), 'clases distintas'
        _CLASES = c
    return _CLASES


_ROTAS = None


def rotas():
    """Detector de R1. Cada mes decide solo con meses anteriores, así que vale para todo 2019."""
    global _ROTAS
    if _ROTAS is None:
        _ROTAS = {m: v for m, v in rp.detectar_rotas(201912).items() if v}
    return _ROTAS


def leer_meses(meses_objetivo, hist):
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in meses_objetivo for j in range(hist)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas(), 'R1')
    return meses_df


# ----------------------------------------------------------------------------------------------------------
# Componentes (hipótesis). Se registran en variantes.py; acá solo la interfaz.
#   comp.extra(meses_df, x, index) -> DataFrame (columnas nuevas) o None
#   comp.peso(cl, X, x, m) -> multiplicadores de peso de las filas de train del mes x, en la ventana que
#                             predice m (o None)
#   comp.hist -> meses de historia que necesita (3 = como la base)
# ----------------------------------------------------------------------------------------------------------

def armar(meses_df, x, componentes):
    X = mod.armar_variables(meses_df, x)
    extras = [c.extra(meses_df, x, X.index) for c in componentes if getattr(c, 'extra', None)]
    extras = [e for e in extras if e is not None]
    return pd.concat([X] + [e.reindex(X.index) for e in extras], axis=1) if extras else X


def leer(componentes, train, meses, filtro_train=None, objetivo=None):
    """Matrices de train (ventana `train`) y de los meses a predecir. filtro_train(ids) -> máscara booleana
    de filas de train a conservar (para la rotación de clientes)."""
    hist = max([3] + [getattr(c, 'hist', 3) for c in componentes])
    meses_df = leer_meses(train + list(meses), hist)
    cl_todas = clases()
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        X = armar(meses_df, x, componentes)
        cl = cl_todas[cl_todas.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria'].reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        w = np.where(cl.to_numpy() == 'BAJA+2', mod.PESO_BAJA2, 1.0)
        for c in componentes:
            if getattr(c, 'peso', None):
                f = c.peso(cl, X, x, objetivo)
                if f is not None:
                    w = w * f
        if filtro_train is not None:
            keep = filtro_train(X.index.to_numpy())
            X, cl, w = X[keep], cl[keep], w[keep]
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(w.astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    X_m = {}
    for m in meses:
        X = armar(meses_df, m, componentes)
        X_m[m] = (X.index.to_numpy(), X[nombres])
    del meses_df
    return X_tr[nombres].to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m


def entrenar_mes(componentes, m, salida, semillas=None, importancia=False):
    """Entrena con la ventana móvil de m y guarda semillas_<m>.npy y clientes_<m>.csv en `salida`."""
    semillas = SEMILLAS if semillas is None else semillas
    if (salida / f'semillas_{m}.npy').exists():
        return
    t = time.perf_counter()
    X, y, w, nombres, X_m = leer(componentes, ventana(m), [m], objetivo=m)
    ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
    del X
    ids, Xp = X_m[m]
    Xp = Xp.to_numpy(np.float32)
    por, imp = [], np.zeros(len(nombres))
    for s in semillas:
        p = mod.parametros_lgb(HP, s)
        assert p['objective'] == 'binary'
        mo = lgb.train(p, ds, num_boost_round=ARBOLES)
        por.append(mo.predict(Xp))
        imp += mo.feature_importance('gain')
    salida.mkdir(parents=True, exist_ok=True)
    np.save(salida / f'semillas_{m}.npy', np.array(por))
    pd.Series(ids).to_csv(salida / f'clientes_{m}.csv', index=False)
    if importancia:
        (pd.Series(imp / imp.sum(), index=nombres).sort_values(ascending=False)
         .to_csv(salida / f'importancia_{m}.csv', header=['gain_pct']))
    print(f'  {salida.name} {m} (train {ventana(m)[0]}-{ventana(m)[-1]}): {time.perf_counter() - t:.0f} s, '
          f'{len(nombres)} variables, {len(y):,} filas', flush=True)


def oof_ventana(componentes, m, carpeta, grupos=5, semillas=(100, 101, 102)):
    """Predicción FUERA DE MUESTRA de cada fila de la ventana de train de m (rotación de clientes en `grupos`):
    cada grupo de clientes se predice con un modelo entrenado con los otros grupos de la misma ventana.
    Solo usa la clase de meses <= m-2 (la de la ventana). Guarda oof_<m>.parquet (cliente, foto_mes, prob)."""
    ruta = carpeta / f'oof_{m}.parquet'
    if ruta.exists():
        return pd.read_parquet(ruta)
    t = time.perf_counter()
    train = ventana(m)
    sin_peso = [x for x in componentes if not getattr(x, 'peso', None)]   # los pesos dependen del OOF
    X, y, w, nombres, _ = leer(sin_peso, train, [], objetivo=m)
    ms = leer_meses(train, 3)
    ids = np.concatenate([mod.armar_variables(ms, x).index.to_numpy() for x in train])
    fm = np.concatenate([np.full(len(ms[x]), x) for x in train])
    del ms
    assert len(ids) == len(y)
    prob = np.zeros(len(y))
    for g in range(grupos):
        fuera = ids % grupos == g
        ds = lgb.Dataset(X[~fuera], label=y[~fuera], weight=w[~fuera], feature_name=nombres, params=o4.DSP,
                         free_raw_data=True).construct()
        for s in semillas:
            mo = lgb.train(mod.parametros_lgb(HP, s), ds, num_boost_round=ARBOLES)
            prob[fuera] += mo.predict(X[fuera]) / len(semillas)
        del ds
    out = pd.DataFrame({'numero_de_cliente': ids, 'foto_mes': fm, 'prob': prob})
    carpeta.mkdir(parents=True, exist_ok=True)
    out.to_parquet(ruta, index=False)
    print(f'  OOF ventana de {m} ({train[0]}-{train[-1]}): {time.perf_counter() - t:.0f} s', flush=True)
    return out


def pred(carpeta, m):
    ids, arr = o4.leer_semillas(carpeta, m)
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def juzgar(nombre, carpeta_n, carpeta_r, meses=MESES_DECIDEN):
    """Regla fijada en PROMPT.md. Métricas de o4.informe (ganancia meseta, 3.900, AUC, Δ AUC por semilla);
    la decisión se recalcula con el margen de 2 meses."""
    fila = o4.informe(nombre, carpeta_n, carpeta_r, clases(), meses=meses)
    d = [fila[f'delta_{m}'] for m in meses]
    media = float(np.mean(d))
    tope_ok = fila['delta_top5k_media'] >= -5
    if all(x > 0 for x in d) and media >= MARGEN and tope_ok:
        res = 'mantenido'
    elif abs(media) < MARGEN and tope_ok:
        res = 'empate'
    else:
        res = 'descartado'
    sube = all(fila['metricas'][m]['delta_auc'] > 2 * fila['metricas'][m]['delta_auc_desvio_semillas'] for m in meses)
    if res != 'mantenido' and sube:
        res += ' (DUDOSO: AUC sube > 2 desvíos en los 2 meses)'
    fila['resultado'] = res
    fila['margen'] = MARGEN
    return fila


def linea(fila, meses=MESES_DECIDEN):
    por_mes = ', '.join(f'{fila["delta_" + str(m)] / 1e6:+.2f}' for m in meses)
    return (f'{fila["prueba"]}: {fila["resultado"]} | Δ meseta media {fila["delta_media"] / 1e6:+.2f} M ({por_mes}) '
            f'| Δ 3.900 media {fila["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {fila["delta_auc_media"]:+.4f}')


def utf8():
    sys.stdout.reconfigure(encoding='utf-8')
