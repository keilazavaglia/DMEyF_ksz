"""Gráfico y tabla de la prueba de semillas (lee resultados/resumen_fino.csv).

El desvío medido entre combinaciones sale chico cuando N se acerca a 30, porque las combinaciones
comparten casi todas las semillas (con N = 29 solo cambia una). Se corrige como en un muestreo sin
reposición de una población de 30:  desvío_real(N) ~ desvío_medido(N) * raíz(29 / (30 - N)).
Además se muestra la referencia teórica desvío(1) / raíz(N), que supone semillas independientes.

Uso:  python semillas/graficar_semillas.py   (desde py/auto_research)
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RES = Path(__file__).resolve().parent / 'resultados'
r = pd.read_csv(RES / 'resumen_fino.csv')
r['g'] = r.ganancia_media / 1e6
r['d'] = r.ganancia_desvio / 1e6
r['d_corr'] = np.where(r.N < 30, r.d * np.sqrt(29 / (30 - r.N.clip(upper=29))), np.nan)
d1 = r[r.N == 1].set_index(['modelo', 'mes']).d
r['d_teo'] = r.apply(lambda f: d1[(f.modelo, f.mes)] / np.sqrt(f.N), axis=1)

# Regla original (01/12): ganancia >= 99 % de N=30, desvío <= mitad del de N=5, coincidencia >= 95 %.
# Se evalúa con el desvío medido y con el corregido.
def cumple(rm, col):
    f = rm.set_index('N')
    g30, d5 = f.loc[30, 'g'], f.loc[5, col]
    return {n: bool(f.loc[n, 'g'] >= 0.99 * g30 and f.loc[n, 'coincidencia'] >= 0.95
                    and (n == 30 or f.loc[n, col] <= 0.5 * d5)) for n in f.index}

minimos = {}
for modelo, rmod in r.groupby('modelo'):
    for col in ['d', 'd_corr']:
        ok = None
        for mes, rm in rmod.groupby('mes'):
            c = cumple(rm, col if col == 'd' else 'd_corr')
            ok = c if ok is None else {n: ok[n] and c[n] for n in ok}
        minimos[(modelo, col)] = next(n for n in sorted(ok) if ok[n])
print('N mínimo por regla:', minimos)

tabla = r[r.N.between(10, 30)].pivot_table(index='N', columns=['modelo', 'mes'], values=['g', 'd', 'd_corr', 'coincidencia'])
tabla.round(3).to_csv(RES / 'tabla_fina.csv')

fig, ejes = plt.subplots(2, 3, figsize=(15, 8), sharex=True)
for i, modelo in enumerate(['it073', 'it069']):
    for j, mes in enumerate([201908, 201909, 201910]):
        ax = ejes[i, j]
        rm = r[(r.modelo == modelo) & (r.mes == mes)].sort_values('N')
        dc = rm.d_corr.fillna(rm.d_teo)
        ax.plot(rm.N, rm.g, 'o-', color='#1f5aa6', ms=3, label='ganancia media')
        ax.fill_between(rm.N, rm.g - dc, rm.g + dc, color='#1f5aa6', alpha=.18, label='± desvío (corregido)')
        ax.axhline(0.99 * rm[rm.N == 30].g.iloc[0], color='gray', ls=':', lw=1, label='99 % de N = 30')
        nmin = minimos[(modelo, 'd_corr')]
        ax.axvline(nmin, color='#c0392b', ls='--', lw=1.2, label=f'N mínimo = {nmin}')
        ax.set_title(f'{modelo.replace("it", "Modelo ")} · {mes}')
        ax.grid(alpha=.3)
        if j == 0:
            ax.set_ylabel('Ganancia meseta (M)')
        if i == 1:
            ax.set_xlabel('Semillas promediadas (N)')
        ax2 = ax.twinx()
        ax2.plot(rm.N[rm.N < 30], dc[rm.N < 30], color='#e67e22', lw=1, label='desvío corregido (eje der.)')
        ax2.plot(rm.N, rm.d_teo, color='#e67e22', lw=1, ls=':', label='desvío teórico σ1/√N')
        ax2.set_ylim(0, rm.d.max() * 1.1)
        if j == 2:
            ax2.set_ylabel('Desvío (M)')
        if i == 0 and j == 0:
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, fontsize=7, loc='lower right')
fig.suptitle('Prueba de semillas: ganancia y estabilidad según la cantidad de semillas (200 combinaciones por N)')
fig.tight_layout()
fig.savefig(RES / 'curva_semillas.png', dpi=130)
print('Guardado', RES / 'curva_semillas.png')
