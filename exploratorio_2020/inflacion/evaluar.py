"""Mide (a), (b) y (c) contra el 73 + R1 nominal con la regla de plan.md. Tarda segundos.

Uso (desde py):  .venv/Scripts/python.exe exploratorio_2020/inflacion/evaluar.py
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

ORACULO = Path('C:/Users/keila/datos/ensayo_2020/oraculo')
PRED = Path('C:/Users/keila/datos/inflacion_2020')
R1 = Path('C:/Users/keila/datos/rotas_reparar/R1')
MESES = [202004, 202005, 202006, 202007, 202008, 202009]
CORTE, GAN, COSTO, MARGEN = 3900, 1_072_500, 27_500, 1.6e6
INFL_VENTANA = {202004: 16.6, 202005: 13.5, 202006: 11.0, 202007: 10.9, 202008: 10.8, 202009: 10.2}  # % (plan.md)


def medir(pred, clase):
    r = ev.evaluar(pred, clase)
    d = clase.merge(pred, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    top = d['clase_ternaria'].to_numpy()[:CORTE]
    r['ganancia_3900'] = int(np.where(top == 'BAJA+2', GAN, -COSTO).sum())
    r['top5k'] = int((d['clase_ternaria'].to_numpy()[:5000] == 'BAJA+2').sum())
    return r


def main():
    filas = []
    for m in MESES:
        clase = pd.read_parquet(ORACULO / f'clase_{m}.parquet')
        ruta_nom = (R1 if (R1 / f'pred_{m}.csv').exists() else PRED / 'nominal') / f'pred_{m}.csv'
        filas.append({'variante': 'nominal', 'mes': m, **medir(pd.read_csv(ruta_nom), clase)})
        for v in ['a', 'b', 'c']:
            ruta = PRED / v / f'pred_{m}.csv'
            if ruta.exists():
                filas.append({'variante': v, 'mes': m, **medir(pd.read_csv(ruta), clase)})
    r = pd.DataFrame(filas)
    r.to_csv(AQUI / 'resultados.csv', index=False)
    pd.set_option('display.width', 220)
    print(r.to_string(index=False))

    base = r[r.variante == 'nominal'].set_index('mes')
    print('\nContra el 73 + R1 nominal (M; corte fijo 3.900). Inflación de la ventana:', INFL_VENTANA)
    for v, g in r[r.variante != 'nominal'].groupby('variante'):
        g = g.set_index('mes')
        d = (g['ganancia_3900'] - base.loc[g.index, 'ganancia_3900']) / 1e6
        cols = ['ganancia_meseta', 'auc', 'top5k']
        extra = {c: round(float((g[c] - base.loc[g.index, c]).mean()), 4) for c in cols}
        media, gana = d.mean(), int((d > 0).sum())
        dauc = extra.get('auc', 0.0)
        if len(d) < len(MESES):
            veredicto = f'incompleto ({len(d)} meses)'
        elif media >= MARGEN / 1e6 and gana >= 4 and dauc >= 0:
            veredicto = 'MEJORA'
        elif abs(media) < MARGEN / 1e6:
            veredicto = 'empate'
        else:
            veredicto = 'pierde'
        print(f'({v}) por mes: {d.round(1).to_dict()} | media {media:+.1f} | gana {gana}/{len(d)} | '
              f'otras (media de Δ): {extra} | {veredicto}')


if __name__ == '__main__':
    main()
