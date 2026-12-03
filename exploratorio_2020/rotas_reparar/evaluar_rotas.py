"""Mide las variantes de reparar.py contra el 73 del ensayo (listas guardadas) con la lectura de plan.md.

Uso (desde py):  .venv/Scripts/python.exe exploratorio_2020/rotas_reparar/evaluar_rotas.py
Salida: resultados.csv (una fila por variante y mes) y resumen por pantalla.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ev', AQUI.parents[1] / 'auto_research' / 'evaluar.py')
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

DATOS = Path('C:/Users/keila/datos/ensayo_2020')
PRED = Path('C:/Users/keila/datos/rotas_reparar')
MESES = [202006, 202007, 202008, 202009]
CORTE = 3900
GAN, COSTO = 1_072_500, 27_500
MARGEN = 1.6e6


def medir(pred, clase):
    r = ev.evaluar(pred, clase)
    d = clase.merge(pred, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    r['ganancia_3900'] = int(np.where(top == 'BAJA+2', GAN, -COSTO).sum())
    return r


def main():
    filas = []
    for m in MESES:
        clase = pd.read_parquet(DATOS / 'oraculo' / f'clase_{m}.parquet')
        ref = pd.read_csv(DATOS / 'pipeline' / 'listas' / f'principal_{m}.csv').rename(columns={'probabilidad': 'prob'})
        filas.append({'variante': '73', 'mes': m, **medir(ref[['numero_de_cliente', 'prob']], clase)})
        for d in sorted(p for p in PRED.iterdir() if p.is_dir()):
            ruta = d / f'pred_{m}.csv'
            if ruta.exists():
                pred = pd.read_csv(ruta)
                fila = {'variante': d.name, 'mes': m, **medir(pred, clase)}
                if d.name == 'control':      # tiene que reproducir el ensayo
                    x = ref.merge(pred, on='numero_de_cliente', suffixes=('_e', '_c'))
                    fila['max_dif_prob_vs_ensayo'] = float((x['prob_e'] - x['prob_c']).abs().max())
                filas.append(fila)
    r = pd.DataFrame(filas)
    r.to_csv(AQUI / 'resultados.csv', index=False)

    base = r[r.variante == '73'].set_index('mes')
    pd.set_option('display.width', 200)
    print(r.to_string(index=False))
    print('\nContra el 73 (M; corte fijo 3.900):')
    res = []
    for v, g in r[~r.variante.isin(['73', 'control'])].groupby('variante'):
        g = g.set_index('mes')
        if len(g) < len(MESES):
            continue
        dg = (g['ganancia_3900'] - base['ganancia_3900']) / 1e6
        dm = (g['ganancia_meseta'] - base['ganancia_meseta']) / 1e6
        da = g['auc'] - base['auc']
        prom = dg[202006] > 0 and dg.mean() >= MARGEN / 1e6 and da.mean() >= 0
        res.append({'variante': v, **{f'd3900_{m}': round(dg[m], 1) for m in MESES},
                    'media_3900': round(dg.mean(), 2), 'media_meseta': round(dm.mean(), 2),
                    'dauc_medio': round(da.mean(), 4), 'prometedora': prom})
    print(pd.DataFrame(res).to_string(index=False))


if __name__ == '__main__':
    main()
