"""Tendencia de las variables principales sobre el VIGENTE (73 + R1). Plan y regla: plan.md de esta carpeta.

Una sola hipótesis: el 73 + R1 de siempre (misma receta, mismas 10 semillas 100-109, mismas ventanas) MÁS
27 columnas de tendencia (3 por cada una de 9 variables principales), calculadas sobre los últimos 4 meses
(m-3 .. m) después de reparar las rotas con R1:

  <var>_pend4   pendiente de la recta de los 4 meses, dividida por el promedio de |valor| de esos meses
                (= "cuánto cambia por mes, en proporción a su nivel"; no depende de la inflación)
  <var>_cv4     coeficiente de variación de los 4 meses (desvío / promedio de |valor|): qué tan inestable es
  <var>_nbaja   meses seguidos en baja, contando hacia atrás desde m (0 a 3)

Con menos de 3 meses con dato, pendiente y CV quedan vacías. Si los 4 meses son 0, pendiente y CV valen 0.

El vigente NO se vuelve a entrenar: se usan sus predicciones guardadas en C:/Users/keila/datos/tanda_seis/vigente
(mismas semillas, misma receta), y el juez es el mismo de la tanda de seis (auto_research/tanda_seis/correr.py).
Octubre (201910) no se predice. Nada de esto toca el pipeline.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/tendencia/correr.py
(retoma: lo que ya está guardado no se vuelve a entrenar)
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TS = cargar('tanda_seis', RAIZ / 'tanda_seis' / 'correr.py')   # juez, ventanas, semillas, vigente guardado
rp, ri = TS.rp, TS.ri                                          # 73, hiperparámetros, R1, detector, clases

SALIDA = Path('C:/Users/keila/datos/tendencia')
VENTANA = 4          # meses de la tendencia: m-3 .. m
MIN_PUNTOS = 3       # con menos meses con dato, pendiente y CV quedan vacías
# Las 9 variables: las de más importancia (gain) del 73 + R1 que son cantidades o montos continuos.
# Se saltean Visa_status (código de estado), Visa_Finiciomora (fecha) y cdescubierto_preacordado (0/1),
# donde una pendiente no tiene sentido; entran las siguientes de la lista.
VARIABLES = ['mcaja_ahorro', 'ctrx_quarter', 'mtarjeta_visa_consumo', 'ctarjeta_visa_transacciones',
             'Visa_mpagospesos', 'mcuentas_saldo', 'mcuenta_corriente', 'mpayroll', 'cpayroll_trx']


def tendencia(meses_df, mes):
    """27 columnas de tendencia para los clientes del mes `mes` (solo usa meses <= mes)."""
    indice = meses_df[mes].index
    partes = {}
    t = np.arange(VENTANA, dtype='float64')                      # 0 = m-3, ..., 3 = m
    for v in VARIABLES:
        # matriz clientes x 4 meses (vacío si el cliente no estaba o el mes no existe)
        V = np.column_stack([
            meses_df[rp.mes_mas(mes, k - (VENTANA - 1))][v].reindex(indice).to_numpy('float64')
            if rp.mes_mas(mes, k - (VENTANA - 1)) in meses_df else np.full(len(indice), np.nan)
            for k in range(VENTANA)])
        ok = ~np.isnan(V)
        n = ok.sum(axis=1)
        Vz = np.where(ok, V, 0.0)
        with np.errstate(invalid='ignore', divide='ignore'):
            t_med = (ok * t).sum(axis=1) / n
            v_med = Vz.sum(axis=1) / n
            dt = np.where(ok, t - t_med[:, None], 0.0)
            dv = np.where(ok, V - v_med[:, None], 0.0)
            pendiente = (dt * dv).sum(axis=1) / (dt ** 2).sum(axis=1)
            nivel = np.abs(Vz).sum(axis=1) / n                       # promedio de |valor|
            desvio = np.sqrt((dv ** 2).sum(axis=1) / n)
            pend = np.where(nivel > 0, pendiente / nivel, 0.0)
            cv = np.where(nivel > 0, desvio / nivel, 0.0)
        pend[n < MIN_PUNTOS] = np.nan
        cv[n < MIN_PUNTOS] = np.nan
        # meses seguidos en baja: m < m-1, m-1 < m-2, m-2 < m-3; se corta en la primera que no baja (o vacío)
        nbaja = np.zeros(len(indice))
        sigue = np.ones(len(indice), dtype=bool)
        for k in range(VENTANA - 1, 0, -1):
            baja = V[:, k] < V[:, k - 1]                             # vacío -> False -> se corta
            sigue &= baja
            nbaja += sigue
        partes[f'{v}_pend{VENTANA}'] = pend.astype('float32')
        partes[f'{v}_cv{VENTANA}'] = cv.astype('float32')
        partes[f'{v}_nbaja'] = nbaja.astype('float32')
    return pd.DataFrame(partes, index=indice)


def leer_ventana(train, meses, clases, rotas):
    """Igual que el vigente de la tanda de seis (R1 y luego las 602 variables del 73) + las 27 de tendencia."""
    mod = rp.mod
    necesarios = sorted(x for x in {rp.mes_mas(x, -j) for x in train + meses for j in range(VENTANA)}
                        if (rp.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')
    t_extra = 0.0
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = mod.armar_variables(meses_df, x)
        t0 = time.perf_counter()
        X = pd.concat([X, tendencia(meses_df, x).reindex(X.index)], axis=1)
        t_extra += time.perf_counter() - t0
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', mod.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    X_m = {}
    for m in meses:
        X = mod.armar_variables(meses_df, m)
        t0 = time.perf_counter()
        X = pd.concat([X, tendencia(meses_df, m).reindex(X.index)], axis=1)
        t_extra += time.perf_counter() - t0
        X_m[m] = (X.index.to_numpy(), X[nombres].to_numpy(np.float32))
    return X_tr.to_numpy(np.float32), pd.concat(y_tr).to_numpy(), np.concatenate(w_tr), nombres, X_m, t_extra


def entrenar(ventana, clases, rotas):
    train, meses = TS.VENTANAS[ventana]
    if all((SALIDA / f'semillas_{m}.npy').exists() for m in meses):
        return None
    t = time.perf_counter()
    X, y, w, nombres, X_m, t_extra = leer_ventana(train, meses, clases, rotas)
    t_datos = time.perf_counter() - t
    ds = rp.lgb.Dataset(X, label=y, weight=w, feature_name=nombres, free_raw_data=True,
                        params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}).construct()
    del X
    por_semilla = {m: [] for m in X_m}
    importancia = np.zeros(len(nombres))
    for s in TS.SEMILLAS:
        mo = rp.lgb.train(rp.mod.parametros_lgb(rp.HP, s), ds, num_boost_round=rp.ARBOLES)
        importancia += mo.feature_importance('gain') / len(TS.SEMILLAS)
        for m, (ids, Xp) in X_m.items():
            por_semilla[m].append(mo.predict(Xp))
    SALIDA.mkdir(parents=True, exist_ok=True)
    for m, (ids, Xp) in X_m.items():
        np.save(SALIDA / f'semillas_{m}.npy', np.array(por_semilla[m]))
        pd.Series(ids).to_csv(SALIDA / f'clientes_{m}.csv', index=False)
    imp = pd.Series(importancia, index=nombres)
    nuevas = imp[[c for c in nombres if c.endswith(('_pend4', '_cv4', '_nbaja'))]]
    resumen = {'segundos_total': round(time.perf_counter() - t), 'segundos_datos': round(t_datos),
               'segundos_columnas_tendencia': round(t_extra, 1), 'variables': len(nombres),
               'parte_importancia_tendencia_%': round(100 * nuevas.sum() / imp.sum(), 2),
               'puesto_mejor_tendencia': int(imp.rank(ascending=False)[nuevas.idxmax()]),
               'top_tendencia': {k: round(100 * v / imp.sum(), 2) for k, v in nuevas.nlargest(10).items()}}
    (AQUI / f'tiempo_importancia_{ventana}.json').write_text(json.dumps(resumen, indent=1), encoding='utf-8')
    print(f'tendencia {ventana}:', json.dumps(resumen, ensure_ascii=False), flush=True)
    return resumen


def pred(m):
    arr = np.load(SALIDA / f'semillas_{m}.npy')
    ids = pd.read_csv(SALIDA / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    print('Rotas detectadas:', {m: len(v) for m, v in rotas.items()}, flush=True)
    clases = ri.clases_2019()
    for ventana in TS.VENTANAS:
        entrenar(ventana, clases, rotas)
    res = TS.juzgar('tendencia de 9 variables (pendiente, CV, meses en baja; 4 meses)', pred, clases)
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(res, indent=1, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
