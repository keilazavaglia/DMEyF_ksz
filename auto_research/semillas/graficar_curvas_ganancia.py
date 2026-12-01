"""Curvas de ganancia según la cantidad de envíos, una curva por N de semillas (sin reentrenar).

Para cada N se promedian las primeras N semillas (100 .. 100+N-1), así las curvas son anidadas:
la de 10 contiene a la de 5, etc. Se grafica la ganancia acumulada (cruda, fina) y la suavizada con el
mismo promedio móvil de evaluar.py (gruesa, la que define la meseta).

Uso:  python semillas/graficar_curvas_ganancia.py   (desde py/auto_research)
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from evaluar import curva_ganancia, VENTANA            # noqa: E402

RES = Path(__file__).resolve().parent / 'resultados'
NS = [1, 5, 10, 15, 20, 30]
COLORES = plt.cm.viridis(np.linspace(0.9, 0.05, len(NS)))
HASTA = 8000                                            # envíos que se muestran

fig, ejes = plt.subplots(2, 3, figsize=(16, 9))
for j, mes in enumerate([201908, 201909, 201910]):
    d = np.load(RES / f'pred_{mes}.npz')
    for i, modelo in enumerate(['it073', 'it069']):
        ax = ejes[i, j]
        for n, color in zip(NS, COLORES):
            curva = curva_ganancia(d['y'], d[modelo][:n].mean(axis=0))[:HASTA] / 1e6
            suave = pd.Series(curva).rolling(VENTANA, center=True, min_periods=1).mean()
            x = np.arange(1, len(curva) + 1)
            ax.plot(x, curva, color=color, lw=0.5, alpha=0.45)
            k = int(suave.idxmax())
            ax.plot(x, suave, color=color, lw=1.8, label=f'N = {n}: meseta {suave[k]:.1f} M en {k + 1:,} envíos')
            ax.plot(k + 1, suave[k], 'o', color=color, ms=5)
        ax.set_title(f'{modelo.replace("it", "Modelo ")} · {mes}')
        ax.set_xlim(1500, HASTA)
        ax.set_ylim(150, None)
        ax.grid(alpha=.3)
        ax.legend(fontsize=7, loc='lower center')
        if j == 0:
            ax.set_ylabel('Ganancia (M)')
        if i == 1:
            ax.set_xlabel('Envíos (clientes estimulados, de mayor a menor probabilidad)')
fig.suptitle('Curvas de ganancia según cantidad de semillas promediadas '
             '(fina: cruda; gruesa: suavizada como en evaluar.py; punto: meseta)')
fig.tight_layout()
fig.savefig(RES / 'curvas_ganancia_semillas.png', dpi=130)
print('Guardado', RES / 'curvas_ganancia_semillas.png')
