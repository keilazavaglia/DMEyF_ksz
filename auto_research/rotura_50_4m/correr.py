"""Rotura del 50 % en las 43 variables de junio 2020, inducida en jul/ago/sep 2019: ¿conviene reparar?
Plan y regla en plan.md (fijados antes de correr).

Entrena el 4m una vez por ventana (10 semillas, datos sanos) y predice cada mes juez en 7 versiones:
sano (control), y para cada forma (cero, vacio): sin_arreglar, reparar_toda, reparar_afectados.
Reutiliza rechequeo_4m/correr.py (lectura del train, hiperparámetros, informe).

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/rotura_50_4m/correr.py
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
spec = importlib.util.spec_from_file_location('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
rp, mod, o4, ts = rc.rp, rc.mod, rc.o4, rc.ts

SALIDA = Path('C:/Users/keila/datos/rotura_50_4m')
FRACCION = 0.5
FORMAS = ['cero', 'vacio']
ARREGLOS = ['sin_arreglar', 'reparar_toda', 'reparar_afectados']


def meses_para(m, rotas):
    """m, m-1, m-2 desde la historia, con R1 de 2019 aplicado (como el 4m)."""
    nec = [rp.mes_mas(m, -k) for k in (2, 1, 0)]
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in nec}
    rp.reparar(meses_df, rotas, 'R1')
    return meses_df


def romper_y_arreglar(meses_df, m, variables, forma, arreglo):
    """Copia de meses_df con el mes m roto (50 % de los clientes, mismos para todas) y el arreglo aplicado."""
    out = dict(meses_df)
    df = meses_df[m].copy()
    rng = np.random.default_rng(m)
    rotos = rng.random(len(df)) < FRACCION
    ant = meses_df[rp.mes_mas(m, -1)]
    for v in variables:
        col = df[v].astype('float64')
        col[rotos] = 0.0 if forma == 'cero' else np.nan
        previo = ant[v].reindex(df.index).astype('float64')        # cliente sin mes anterior -> NaN
        if arreglo == 'reparar_toda':
            col = previo
        elif arreglo == 'reparar_afectados':
            col = col.where(~rotos, previo)
        df[v] = col
    out[m] = df
    return out


def guardar(carpeta, m, ids, preds):
    carpeta.mkdir(parents=True, exist_ok=True)
    np.save(carpeta / f'semillas_{m}.npy', np.array(preds))
    pd.Series(ids).to_csv(carpeta / f'clientes_{m}.csv', index=False)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    variables = rp.detectar_rotas(202006)[202006]                  # solo los nombres (declarado en el plan)
    assert len(variables) == 43, len(variables)
    print('Variables que se rompen (43 de 202006):', ', '.join(variables), flush=True)
    clases = rc.ri.clases_2019()
    versiones = ['sano'] + [f'{f}_{a}' for f in FORMAS for a in ARREGLOS]

    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((SALIDA / v / f'semillas_{m}.npy').exists() for v in versiones for m in meses):
            continue
        t = time.perf_counter()
        X, y, w, nombres, _ = rc.leer('referencia', train, [], clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
        del X
        modelos = []
        for s in ts.SEMILLAS:
            p = mod.parametros_lgb(rc.HP, s)
            assert p['objective'] == 'binary'
            modelos.append(lgb.train(p, ds, num_boost_round=rc.ARBOLES))
        print(f'{ventana} ({train[0]}-{train[-1]}): {len(modelos)} semillas en {time.perf_counter() - t:.0f} s',
              flush=True)
        for m in meses:
            base = meses_para(m, rotas)
            for v in versiones:
                md = base if v == 'sano' else romper_y_arreglar(base, m, variables, *v.split('_', 1))
                Xm = mod.armar_variables(md, m)[nombres]
                guardar(SALIDA / v, m, Xm.index.to_numpy(), [mo.predict(Xm.to_numpy(np.float32)) for mo in modelos])
            print(f'  {m}: {len(versiones)} versiones predichas', flush=True)

    # Control: "sano" tiene que reproducir el 4m guardado (todas las semillas)
    dif = 0.0
    for m in ts.MESES:
        ids_c, c = o4.leer_semillas(SALIDA / 'sano', m)
        ids_g, g = o4.leer_semillas(rc.REFERENCIA, m)
        assert (ids_c == ids_g).all(), f'{m}: clientes distintos'
        dif = max(dif, float(np.abs(c - g).max()))
    print(f'CONTROL sano vs 4m guardado (10 semillas): diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('El control no reproduce el 4m guardado: se frena antes de juzgar.')

    res = {}
    def fila(nombre, carpeta, ref):
        f = o4.informe(nombre, carpeta, ref, clases)
        por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
        print(f'{nombre}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
              f'Δ 3.900 {f["delta_3900_media"] / 1e6:+.2f} M | Δ top5k {f["delta_top5k_media"]:+.1f} | '
              f'Δ AUC {f["delta_auc_media"]:+.4f}', flush=True)
        return f
    for forma in FORMAS:
        sin = SALIDA / f'{forma}_sin_arreglar'
        res[f'{forma}: daño (sin_arreglar vs sano)'] = fila(f'{forma} sin_arreglar vs sano', sin, rc.REFERENCIA)
        for a in ('reparar_toda', 'reparar_afectados'):
            res[f'{forma}: {a} vs sin_arreglar'] = fila(f'{forma} {a} vs sin_arreglar', SALIDA / f'{forma}_{a}', sin)
            res[f'{forma}: {a} vs sano'] = fila(f'{forma} {a} vs sano', SALIDA / f'{forma}_{a}', rc.REFERENCIA)
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding='utf-8')


if __name__ == '__main__':
    main()
