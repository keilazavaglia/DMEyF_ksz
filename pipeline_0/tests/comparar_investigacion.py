"""Control: las variables que guarda el pipeline son las MISMAS que arma el código del auto-research.

    python tests/comparar_investigacion.py --mes 201906 [--store store] [--investigacion <py>/auto_research]
           [--historia C:/Users/keila/datos/ensayo_2020/historia_2019] [--rotas <py>/ensayo_2020/rotas.py]

Para un mes ya cargado en el pipeline, arma las variables con las funciones originales (armar_variables de
iteraciones/073, baseline_ksz.py + transformar_montos de inflacion/a_mediana, R1 de ensayo_2020/rotas.py) a partir
de la historia del ensayo, y las compara columna por columna con store/features/<receta>/<mes>.parquet.
Pasa si tienen las mismas columnas en el mismo orden, los mismos clientes, los mismos vacíos y una diferencia
máxima menor a 1e-5 (float32). Es el único archivo del pipeline que mira el código de investigación: sirve para
controlar la copia, no lo usa la corrida mensual.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--mes', type=int, required=True)
    p.add_argument('--store', default=str(ROOT / 'store'))
    p.add_argument('--investigacion', default=str(PY / 'auto_research'))
    p.add_argument('--historia', default='C:/Users/keila/datos/ensayo_2020/historia_2019')
    p.add_argument('--rotas', default=str(PY / 'ensayo_2020' / 'rotas.py'))
    a = p.parse_args(argv)
    inv = Path(a.investigacion)
    it73 = cargar('it073', inv / 'iteraciones' / '073' / 'script.py')
    base = cargar('base', inv / 'baseline_ksz.py')
    infl = cargar('infl', inv / 'inflacion' / 'a_mediana' / 'script.py')
    rotas = cargar('rotas', Path(a.rotas))

    m = a.mes
    hist = Path(a.historia)
    meses = sorted(int(x.stem) for x in hist.glob('*.parquet') if int(x.stem) <= m)
    # Las rotas de cada mes salen de la base del pipeline (regla de Jaqui desde el 06/12/2026): así el control mide
    # solo la copia de las recetas y de la reparación, no la diferencia entre detectores. (La reparación de la
    # investigación encadena hasta 4 meses y la del pipeline sin tope: solo difieren con 5+ meses seguidos rotos.)
    import sqlite3
    con = sqlite3.connect(Path(a.store) / 'pipeline.sqlite')
    det = {}
    for mes, var in con.execute('SELECT month, variable FROM column_profile WHERE broken = 1'):
        det.setdefault(mes, []).append(var)
    con.close()
    necesarios = [x for x in meses if x >= it73.mes_menos(m, 2)]
    necesarios = sorted(set(necesarios) | set(rotas.meses_extra_para_encadenar(necesarios, det, set(meses))))
    ok = True
    for receta in ('r4m', 'sombra'):
        dfs = {x: pd.read_parquet(hist / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
        for df in dfs.values():
            df.drop(columns=[c for c in ('clase_ternaria',) if c in df.columns], inplace=True)
        rotas.reparar_r1(dfs, det)
        if receta == 'r4m':
            X = it73.armar_variables(dfs, m)
        else:
            for x, df in dfs.items():
                infl.transformar_montos(df, x)
            X = base.armar_variables(dfs, m)
        X = X.sort_index()
        P = pd.read_parquet(Path(a.store) / 'features' / receta / f'{m}.parquet').set_index('numero_de_cliente')
        P = P.drop(columns=['foto_mes'])
        print(f'== {receta} {m}: investigación {X.shape}, pipeline {P.shape}; rotas del mes según el pipeline: '
              f'{det.get(m, [])}')
        if list(X.columns) != list(P.columns):
            faltan = [c for c in X.columns if c not in P.columns]
            sobran = [c for c in P.columns if c not in X.columns]
            print(f'   columnas distintas: faltan {faltan[:10]}, sobran {sobran[:10]}; mismo conjunto en otro orden: '
                  f'{set(X.columns) == set(P.columns)}')
            ok = False
            P = P.reindex(columns=X.columns)
        if not X.index.equals(P.index):
            print(f'   clientes distintos: {len(X.index.symmetric_difference(P.index))}')
            ok = False
            continue
        x, y = X.to_numpy(np.float32), P.to_numpy(np.float32)
        nan_dif = (np.isnan(x) != np.isnan(y)).sum(axis=0)
        both = ~np.isnan(x) & ~np.isnan(y)
        dif = np.where(both, np.abs(x - y) / np.maximum(1, np.abs(x)), 0).max(axis=0)
        malos = [(c, int(n), float(d)) for c, n, d in zip(X.columns, nan_dif, dif) if n or d > 1e-5]
        if malos:
            ok = False
            print(f'   {len(malos)} columnas con diferencias (columna, vacíos distintos, dif. relativa máx.):')
            for r in malos[:20]:
                print('     ', r)
        else:
            print('   iguales (vacíos idénticos, diferencia relativa < 1e-5).')
    print('RESULTADO:', 'OK' if ok else 'HAY DIFERENCIAS')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
