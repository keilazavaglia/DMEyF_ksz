"""Optuna con ventana larga (tarea 6, condicional). Plan y regla en plan.md, fijados antes de correr.

Reusa el procedimiento de auto_research/optuna_4meses/correr.py cambiando solo los meses de la búsqueda
(train 201901-05 -> valida 201907) y la carpeta donde guarda. Juez: agosto (train 201901-06) y septiembre
(train 201901-07) con los hiperparámetros elegidos, contra el modelo 4m con 4 meses (guardado).
Complemento 2020 (exploratorio): esos hiperparámetros con ventana de 10 meses en 202001-04 contra el
modelo 4m con 4 meses.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/optuna_largo/correr.py
(retoma: lo que ya está guardado no se repite)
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


o4 = cargar('optuna_4m', RAIZ / 'optuna_4meses' / 'correr.py')
rc = cargar('rechequeo', RAIZ / 'rechequeo_4m' / 'correr.py')        # leer() con la receta 73 + R1
cj = cargar('cj', RAIZ.parent / 'exploratorio_2020' / 'comparacion_jaqui' / 'correr_r1.py')
ts, rp, ri, ev = o4.ts, o4.rp, o4.ri, o4.ev

# Único cambio contra optuna_4meses: meses de la búsqueda y carpeta de salida (variables globales que usan
# datos_busqueda, buscar y remedir).
o4.TRAIN_INT, o4.VALID_INT = [201901, 201902, 201903, 201904, 201905], 201907
o4.AQUI = AQUI

SALIDA = Path('C:/Users/keila/datos/optuna_largo')
REF = o4.SALIDA / 'modelo_4m'                                         # modelo 4m, 4 meses, 10 semillas
JUEZ = {201908: [201901, 201902, 201903, 201904, 201905, 201906],     # 6 meses
        201909: [201901, 201902, 201903, 201904, 201905, 201906, 201907]}   # 7 meses
HP4M = json.loads((RAIZ / 'optuna_4meses' / 'hiperparametros.json').read_text())


def entrenar_mes(hp, arboles, m, train, clases, rotas, carpeta, semillas):
    if (carpeta / f'semillas_{m}.npy').exists():
        return
    t = time.perf_counter()
    X, y, w, nombres, X_m = rc.leer('referencia', train, [m], clases, rotas)
    ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
    del X
    ids, Xp = X_m[m]
    por = []
    for s in semillas:
        p = rp.mod.parametros_lgb(hp, s)
        assert p['objective'] == 'binary'
        por.append(lgb.train(p, ds, num_boost_round=arboles).predict(Xp))
    carpeta.mkdir(parents=True, exist_ok=True)
    np.save(carpeta / f'semillas_{m}.npy', np.array(por))
    pd.Series(ids).to_csv(carpeta / f'clientes_{m}.csv', index=False)
    print(f'{carpeta.name} {m} (train {train[0]}-{train[-1]}): {time.perf_counter() - t:.0f} s', flush=True)


def control(clases, rotas):
    """Modelo 4m con este código (semilla 100, train 201903-06, agosto) = la semilla 100 guardada."""
    hp = {k: HP4M[k] for k in o4.ESPACIO}
    carpeta = SALIDA / 'control_4m_s100'
    entrenar_mes(hp, int(HP4M['arboles']), 201908, [201903, 201904, 201905, 201906], clases, rotas, carpeta, [100])
    ids_c, c = o4.leer_semillas(carpeta, 201908)
    ids_g, g = o4.leer_semillas(REF, 201908)
    assert (ids_c == ids_g).all()
    dif = float(np.abs(c[0] - g[0]).max())
    print(f'CONTROL modelo 4m semilla 100 (agosto): diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('El control no reproduce el modelo 4m guardado: se frena.')


def complemento_2020(hp, arboles):
    """Exploratorio: hiperparámetros largos con 10 meses contra modelo 4m con 4 meses, 202001-04."""
    rotas = cj.rep.detectar_rotas(max(cj.inf.MESES))
    pres = cj.clases_presencia()
    hp4 = {k: HP4M[k] for k in o4.ESPACIO}
    filas = []
    for nombre, kw in (('modelo_4m_v4', dict(ventana=4, hp=hp4, arboles=int(HP4M['arboles']))),
                       ('largo_v10', dict(ventana=10, hp=hp, arboles=arboles))):
        carpeta = SALIDA / '2020' / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        for m in cj.MESES_2020:
            ruta = carpeta / f'pred_{m}.csv'
            if not ruta.exists():
                pred, _, t = cj.predecir(m, rotas, pres, **kw)
                pred.to_csv(ruta, index=False)
                print(f'2020 {nombre} {m}: {t}', flush=True)
            filas.append({'variante': nombre, **cj.medir_mes(m, pd.read_csv(ruta))})
    r = pd.DataFrame(filas)
    ref = r[r.variante == 'modelo_4m_v4'].set_index('mes')['ganancia_3900']
    r['dif_3900_vs_4m'] = r['ganancia_3900'] - r['mes'].map(ref)
    r.to_csv(AQUI / 'complemento_2020.csv', index=False)
    print(r.to_string(index=False), flush=True)
    return r.to_dict(orient='records')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    control(clases, rotas)
    dtrain, dvalid, ids_va, X_va, clase_va = o4.datos_busqueda(clases, rotas)
    trials = o4.buscar(dtrain, dvalid, ids_va, X_va, clase_va)
    rem = o4.remedir(trials, dtrain, ids_va, X_va, clase_va)
    del dtrain, dvalid
    el = rem.sort_values('meseta_5semillas', ascending=False).iloc[0]
    hp = {k: (int(el[k]) if o4.ESPACIO[k][2] == 'int' else float(el[k])) for k in o4.ESPACIO}
    arboles = int(el['arboles'])
    elegido = {**hp, 'arboles': arboles, 'intento': int(el['intento']),
               'lr_x_arboles': round(hp['learning_rate'] * arboles, 2)}
    (AQUI / 'hiperparametros.json').write_text(json.dumps(elegido, indent=2))
    print('Elegido (modelo largo):', elegido, flush=True)
    for m, train in JUEZ.items():
        entrenar_mes(hp, arboles, m, train, clases, rotas, SALIDA / 'juez', ts.SEMILLAS)
    fila = o4.informe('modelo largo (búsqueda 201901-05 -> 201907; juez ventana 6/7 meses)',
                      SALIDA / 'juez', REF, clases, meses=tuple(JUEZ))
    fila['hp_largo'] = elegido
    fila['hp_modelo_4m'] = HP4M
    (AQUI / 'resultado.json').write_text(json.dumps(fila, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    print(json.dumps(fila, indent=1, ensure_ascii=False, default=float), flush=True)
    fila['complemento_2020'] = complemento_2020(hp, arboles)
    (AQUI / 'resultado.json').write_text(json.dumps(fila, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')


if __name__ == '__main__':
    main()
