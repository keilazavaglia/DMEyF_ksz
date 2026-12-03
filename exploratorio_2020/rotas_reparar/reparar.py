"""Reparar variables rotas en 202006-202009 (EXPLORATORIO 2020; plan en plan.md, fijado antes de correr).

Idea: cuando una variable llega "rota" (casi todos los clientes en 0 o vacío por una falla de carga), en vez
de dejarla así se la reemplaza ANTES de armar lags y deltas. Así se arreglan de una vez el mes roto y los
lags/deltas de los dos meses siguientes, que leen el valor ya reparado.

Ejemplo chico: mrentabilidad del cliente 7 vale 120 en 202005 y llega 0 en 202006 (rota).
  - V0  (vacío)        : 202006 -> NaN       (el árbol lo manda a la rama de faltantes)
  - R1/R2 (mes anterior): 202006 -> 120       (delta 0: "no cambió", lo más honesto que sabemos)
  - cliente sin 202005  : R1/R2 -> NaN ; R3/R4 -> mediana de mrentabilidad en 202005
  - R2/R4 además agregan rep_mrentabilidad = 1 en las filas de 202006 (0 en el resto).

Detector (congelado con 2019, ver diagnostico.py): una variable está rota en m si el % de clientes con
valor distinto de 0 cae a menos del 2 % de su "nivel normal" (mediana de los últimos 6 meses sanos
anteriores a m) y ese nivel equivale a >= 1.000 clientes. Solo mira meses anteriores a m.

Lo demás es el 73 del ensayo, sin cambios: variables de iteraciones/073, hiperparámetros de la 7, 400
árboles, peso 2 a BAJA+2, undersampling r = 0,1, ventana m-5..m-2, 10 semillas (100-109).

Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/rotas_reparar/reparar.py control V0 R1 R2 R3 R4
  control = sin reparar, solo 202006: tiene que dar lo mismo que el ensayo (control del script).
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
AUTO = AQUI.parents[1] / 'auto_research'
DATOS = Path('C:/Users/keila/datos/ensayo_2020')
HISTORIA = DATOS / 'pipeline' / 'historia'
ORACULO = DATOS / 'oraculo'
SALIDA = Path('C:/Users/keila/datos/rotas_reparar')          # predicciones (fuera de OneDrive)
MESES = [202006, 202007, 202008, 202009]
SEMILLAS = list(range(100, 110))
VENTANA = 4

# Detector congelado (calibrado solo con 2019)
CAIDA_PERFIL, MIN_CLIENTES, VENTANA_PERFIL = 0.02, 1000, 6
MAX_ENCADENADOS = 4        # si está rota más de 4 meses seguidos, deja de copiarse: queda vacía
# (era 3 en la corrida del plan; KSZ lo subió a 4 el 03/12 después de la corrida. No cambia lo medido:
#  ninguna variable estuvo rota dos meses seguidos en 201901-202009.)

VARIANTES = {   # nombre: (qué se hace con la rota, qué recibe el cliente sin mes anterior, indicador)
    'control': (None, None, False),
    'V0': ('vacio', None, False),
    'R1': ('anterior', 'vacio', False),
    'R2': ('anterior', 'vacio', True),
    'R3': ('anterior', 'mediana', False),
    'R4': ('anterior', 'mediana', True),
}


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.path.insert(0, str(AUTO))
mod = cargar('it073', AUTO / 'iteraciones' / '073' / 'script.py')
ev = cargar('evaluar', AUTO / 'evaluar.py')
HP = json.loads((AUTO / mod.ARCHIVO_HIPERPARAMETROS).read_text())
ARBOLES = int(HP['best_iteration_interno'])                    # 400, como en el ensayo


def mes_mas(m, k):
    i = (m // 100) * 12 + m % 100 - 1 + k
    return (i // 12) * 100 + i % 12 + 1


def detectar_rotas(hasta):
    """{mes: [variables rotas]} para todos los meses de la historia <= hasta. Cada mes decide solo con
    sus meses anteriores (el nivel normal no usa el futuro)."""
    meses = [m for m in sorted(int(p.stem) for p in HISTORIA.glob('*.parquet')) if m <= hasta]
    frac, n = {}, {}
    for m in meses:
        df = pd.read_parquet(HISTORIA / f'{m}.parquet')
        cols = [c for c in df.columns if c not in mod.NO_VARIABLES]
        frac[m] = (df[cols].fillna(0) != 0).mean()
        n[m] = len(df)
    F = pd.DataFrame(frac)
    sanos = {v: [] for v in F.index}
    rotas = {m: [] for m in meses}
    for m in meses:
        for v in F.index:
            previos = sanos[v][-VENTANA_PERFIL:]
            rota = False
            if previos:
                nivel = float(np.median(previos))
                rota = F.at[v, m] < CAIDA_PERFIL * nivel and nivel * n[m] >= MIN_CLIENTES
            if rota:
                rotas[m].append(v)
            else:
                sanos[v].append(F.at[v, m])
    return rotas


def reparar(meses_df, rotas, variante):
    """Modifica meses_df en el lugar, del mes más viejo al más nuevo (así m-1 ya está reparado).
    Devuelve un resumen de lo hecho."""
    accion, sin_anterior, indicador = VARIANTES[variante]
    if accion is None:
        return {}
    meses = sorted(meses_df)
    reparadas = sorted({v for m in meses for v in rotas.get(m, [])})
    if indicador:                                   # una columna 0/1 por variable reparada, en todos los meses
        for m in meses:
            for v in reparadas:
                meses_df[m][f'rep_{v}'] = np.float32(0)
    resumen, seguidas = {}, {}
    for m in meses:
        lista = rotas.get(m, [])
        if not lista:
            continue
        df = meses_df[m]
        ant = mes_mas(m, -1)
        for v in lista:
            seguidas[v] = seguidas.get(v, 0) + 1 if rotas.get(ant) and v in rotas[ant] else 1
            if accion == 'vacio' or ant not in meses_df or seguidas[v] > MAX_ENCADENADOS:
                df[v] = np.nan
            else:
                previo = meses_df[ant][v]                    # mes anterior, ya reparado si también estaba roto
                nuevo = previo.reindex(df.index)             # cliente sin mes anterior -> NaN
                if sin_anterior == 'mediana':
                    nuevo = nuevo.where(df.index.isin(previo.index), previo.median())
                df[v] = nuevo.astype(df[v].dtype if df[v].dtype.kind == 'f' else 'float64')
            if indicador:
                df[f'rep_{v}'] = np.float32(1)
        resumen[m] = lista
    return resumen


def predecir(variante, m, rotas):
    """Entrena con m-5..m-2 (clase del oráculo, igual a la calculada por presencia en el ensayo) y predice m."""
    train = [mes_mas(m, -k) for k in range(VENTANA + 1, 1, -1)]
    necesarios = sorted({mes_mas(x, -k) for x in train + [m] for k in range(3)})
    meses_df = {x: pd.read_parquet(HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    hecho = reparar(meses_df, rotas, variante)
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = pd.read_parquet(ORACULO / f'clase_{x}.parquet').set_index('numero_de_cliente')['clase_ternaria']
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
    for s in SEMILLAS:
        modelo = lgb.train(mod.parametros_lgb(HP, s), dtrain, num_boost_round=ARBOLES)
        pred += modelo.predict(X_m) / len(SEMILLAS)
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': pred}), hecho, len(nombres)


def main():
    rotas = detectar_rotas(max(MESES))
    print('Rotas detectadas:', {m: len(v) for m, v in rotas.items() if v}, flush=True)
    for variante in sys.argv[1:]:
        for m in ([202006] if variante == 'control' else MESES):
            ruta = SALIDA / variante / f'pred_{m}.csv'
            if ruta.exists():
                print(f'{variante} {m}: ya estaba', flush=True)
                continue
            t = time.perf_counter()
            pred, hecho, nvar = predecir(variante, m, rotas)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            pred.to_csv(ruta, index=False)
            print(f'{variante} {m}: {time.perf_counter() - t:.0f} s, {nvar} variables, '
                  f'reparado {({k: len(v) for k, v in hecho.items()})}', flush=True)


if __name__ == '__main__':
    main()
