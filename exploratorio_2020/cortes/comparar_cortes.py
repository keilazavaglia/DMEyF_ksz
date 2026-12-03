"""Compara reglas de corte sobre las probabilidades guardadas del ensayo 2020 (ver cortes/reglas.md).
No entrena nada: solo lee las listas y la clase del oráculo. Tarda segundos.

Uso (desde py/exploratorio_2020):  ../.venv/Scripts/python.exe cortes/comparar_cortes.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATOS = Path('C:/Users/keila/datos/ensayo_2020')
AQUI = Path(__file__).resolve().parent
MESES = [202000 + m for m in range(1, 10)]
EVALUADOS = MESES[2:]                     # 202003 .. 202009
GAN, COSTO = 1_072_500, 27_500
FIJO, PISO, TECHO = 3900, 2000, 12000


def mes_menos(m, k):
    i = (m // 100) * 12 + m % 100 - 1 - k
    return (i // 12) * 100 + i % 12 + 1


def curva(estr, mes):
    """Probabilidades ordenadas de mayor a menor y ganancia acumulada con la clase real."""
    d = pd.read_csv(DATOS / 'pipeline' / 'listas' / f'{estr}_{mes}.csv')
    c = pd.read_parquet(DATOS / 'oraculo' / f'clase_{mes}.parquet')
    d = d.merge(c, on='numero_de_cliente').sort_values('probabilidad', ascending=False, kind='stable')
    g = np.cumsum(np.where(d['clase_ternaria'].to_numpy() == 'BAJA+2', GAN, -COSTO))
    return d['probabilidad'].to_numpy(), g


def main():
    filas = []
    for estr in ('principal', 'sombra'):
        info = {}                                     # por mes: N óptimo y umbral en ese N
        for m in MESES:
            p, g = curva(estr, m)
            n = int(np.argmax(g) + 1)
            info[m] = {'p': p, 'g': g, 'n_opt': n, 'umbral': p[n - 1]}
        for m in EVALUADOS:
            p, g = info[m]['p'], info[m]['g']
            previos = [mes_menos(m, k) for k in (2, 3, 4) if mes_menos(m, k) in info]
            n_por_umbral = lambda u: int((p >= u).sum())          # noqa: E731
            n_ps = n_por_umbral(np.median([info[x]['umbral'] for x in previos]))
            reglas = {
                'F_fijo': FIJO,
                'A_ultimo_optimo': info[mes_menos(m, 2)]['n_opt'],
                'S_suavizado': int(np.median([info[x]['n_opt'] for x in previos])),
                'P_probabilidad': n_por_umbral(info[mes_menos(m, 2)]['umbral']),
                'PS_prob_suavizada': n_ps,
                'PSmas_piso_techo': int(np.clip(n_ps, PISO, TECHO)),
            }
            for regla, n in reglas.items():
                n = max(1, min(n, len(g)))
                filas.append({'estrategia': estr, 'mes': m, 'regla': regla, 'n': n, 'n_optimo': info[m]['n_opt'],
                              'ganancia': int(g[n - 1]), 'sobre_mejor': round(g[n - 1] / g.max(), 4)})
    t = pd.DataFrame(filas)
    t.to_csv(AQUI / 'resultados_cortes.csv', index=False)

    res = t.groupby(['estrategia', 'regla']).agg(suma=('ganancia', 'sum'), peor_mes=('sobre_mejor', 'min'))
    for estr in ('principal', 'sombra'):
        f = res.loc[(estr, 'F_fijo')]
        r = res.loc[estr].copy()
        r['dif_vs_fijo_%'] = ((r['suma'] / f['suma'] - 1) * 100).round(1)
        r['veredicto'] = np.where(r['dif_vs_fijo_%'].abs() < 2, 'empate',
                                  np.where((r['dif_vs_fijo_%'] >= 2) & (r['peor_mes'] >= f['peor_mes']),
                                           'gana', 'pierde o no robusta'))
        r.loc['F_fijo', 'veredicto'] = 'referencia'
        print(f'\n== {estr} ==\n', r.to_string())
    pd.set_option('display.width', 200)
    print('\n', t.pivot_table(index=['estrategia', 'mes', 'n_optimo'], columns='regla', values='n').to_string())
    print('\n', t.pivot_table(index=['estrategia', 'mes'], columns='regla', values='sobre_mejor').to_string())


if __name__ == '__main__':
    main()
