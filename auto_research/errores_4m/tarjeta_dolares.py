"""¿En las bajas perdidas sube "saldo de tarjeta + dólares vendidos" con los meses? (pedido de KSZ, 09/12/2026).

Descriptivo, sin modelo. Grupos como en evolucion.py (lista de 4.100 del modelo 4m en 201907/08/09):
FN = BAJA+2 fuera de la lista (perdidas), FP = CONTINUA en la lista (arriba), TN = CONTINUA fuera (muestra de
20.000 por mes) y TP = BAJA+2 en la lista (contexto). k = meses antes del mes de la lista (-6 ... 0).
  tarjeta = Visa_msaldototal + Master_msaldototal (vacío o negativo = 0)
  dolares_vendidos = mforex_sell (vacío = 0)
  suma = tarjeta + dolares_vendidos
Por grupo y k: % con valor > 0, promedio, mediana de todos, y por cliente (los que estaban en k = -6 y en k):
% que subió respecto de k = -6 y mediana del cambio. R1 aplicado. Octubre no se lee.
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/errores_4m/tarjeta_dolares.py
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('errores_4m', AQUI / 'correr.py')
er = importlib.util.module_from_spec(spec)
spec.loader.exec_module(er)
rc, rp, o4 = er.rc, er.rp, er.o4
ORDEN = ['FN', 'FP', 'TN', 'TP']


def medidas(d):
    pos = lambda c: d[c].astype('float64').fillna(0).clip(lower=0)
    t = pos('Visa_msaldototal') + pos('Master_msaldototal')
    v = pos('mforex_sell')
    return pd.DataFrame({'tarjeta': t, 'dolares_vendidos': v, 'suma': t + v})


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    pred = o4.pred_de(rc.REFERENCIA)
    necesarios = sorted({rp.mes_mas(m, -k) for m in er.MESES for k in range(7)})
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')
    rng = np.random.default_rng(er.SEMILLA)
    partes = []
    for m in er.MESES:
        p = pred(m).set_index('numero_de_cliente')['prob']
        cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(p.index)
        lista = p.rank(ascending=False, method='first') <= er.CORTE
        g = pd.Series(None, index=p.index, dtype=object)
        g[(cl == 'BAJA+2') & lista] = 'TP'
        g[(cl == 'BAJA+2') & ~lista] = 'FN'
        g[(cl == 'CONTINUA') & lista] = 'FP'
        tn = g.index[(cl == 'CONTINUA') & ~lista]
        g[rng.choice(tn, size=er.N_TN, replace=False)] = 'TN'
        g = g.dropna()
        base = None
        for k in range(-6, 1):
            d = meses_df[rp.mes_mas(m, k)]
            presente = g.index.isin(d.index)
            x = medidas(d).reindex(g.index)
            x[~presente] = np.nan
            if k == -6:
                base = x.copy()
            for c in ['tarjeta', 'dolares_vendidos', 'suma']:
                x[f'{c}_cambio'] = x[c] - base[c]
            x['grupo'], x['k'], x['mes'] = g.to_numpy(), k, m
            partes.append(x)
    d = pd.concat(partes)
    filas = []
    for (grupo, k), s in d.groupby(['grupo', 'k']):
        for c in ['tarjeta', 'dolares_vendidos', 'suma']:
            v, ch = s[c].dropna(), s[f'{c}_cambio'].dropna()
            filas.append({'grupo': grupo, 'k': k, 'medida': c, 'clientes': len(v),
                          'pct_mayor_0': round(100 * (v > 0).mean(), 1), 'promedio': round(v.mean()),
                          'mediana': round(v.median()), 'mediana_si_tiene': round(v[v > 0].median()),
                          'pct_subio_vs_k-6': round(100 * (ch > 0).mean(), 1),
                          'pct_bajo_vs_k-6': round(100 * (ch < 0).mean(), 1),
                          'mediana_cambio_vs_k-6': round(ch.median())})
    r = pd.DataFrame(filas)
    (AQUI / 'resultados').mkdir(exist_ok=True)
    r.to_csv(AQUI / 'resultados' / 'tarjeta_dolares.csv', index=False)
    pd.set_option('display.width', 250)
    for c in ['suma', 'tarjeta', 'dolares_vendidos']:
        for medida in ['pct_mayor_0', 'promedio', 'mediana_si_tiene', 'pct_subio_vs_k-6', 'pct_bajo_vs_k-6']:
            t = r[r.medida == c].pivot(index='grupo', columns='k', values=medida).reindex(ORDEN)
            print(f'\n{c} — {medida}')
            print(t.to_string())
    print('\nClientes por grupo (k = 0):', r[(r.k == 0) & (r.medida == 'suma')].set_index('grupo')['clientes'].to_dict())


if __name__ == '__main__':
    main()
