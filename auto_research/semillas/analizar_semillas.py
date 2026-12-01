"""Analiza la prueba de semillas: ganancia, estabilidad y coincidencia de enviados según N.

Para cada mes y modelo (73 y 69) y cada N en 1, 5, 10, 15, 20, 25, 30:
- sortea 200 combinaciones de N semillas entre las 30 (sin repetir dentro de la combinación);
- promedia sus predicciones y mide la ganancia meseta (la misma de evaluar.py);
- mide qué % de los enviados coincide con el ensamble de las 30, enviando la misma cantidad de
  clientes que el ensamble de 30 en ese mes (así se compara la lista, no el corte).
Regla fijada ANTES de mirar (01/12/2026): el N más chico que en los 3 meses cumpla
  (1) ganancia media a menos de 1 % de N = 30, (2) desvío <= la mitad del desvío de N = 5,
  (3) coincidencia media >= 95 % con N = 30.

Uso:  python semillas/analizar_semillas.py            (desde py/auto_research)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from evaluar import curva_ganancia, VENTANA            # noqa: E402  (misma ganancia meseta que el auto-research)

RES = Path(__file__).resolve().parent / 'resultados'
NS = [1, 5, 10, 15, 20, 25, 30]
# Con --fino: todos los N de 10 a 30 (pedido de KSZ, 01/12/2026), mismas predicciones, sin reentrenar.
FINO = '--fino' in sys.argv
if FINO:
    NS = [1, 5] + list(range(10, 31))
SUFIJO = '_fino' if FINO else ''
N_COMBINACIONES = 200
rng = np.random.default_rng(12345)


def meseta(y, score):
    """Ganancia meseta y cantidad de envíos (promedio móvil centrado de VENTANA clientes)."""
    suave = pd.Series(curva_ganancia(y, score)).rolling(VENTANA, center=True, min_periods=1).mean().to_numpy()
    i = int(np.argmax(suave))
    return suave[i], i + 1


def top(score, k):
    return set(np.argsort(-score, kind='stable')[:k])


filas = []
for archivo in sorted(RES.glob('pred_*.npz')):
    mes = int(archivo.stem.split('_')[1])
    d = np.load(archivo)
    y = d['y']
    for modelo in ['it073', 'it069']:
        P = d[modelo]                                   # (30 semillas, clientes)
        g30, envios30 = meseta(y, P.mean(axis=0))
        top30 = top(P.mean(axis=0), envios30)
        for n in NS:
            combos = [np.arange(30)] if n == 30 else [rng.choice(30, n, replace=False) for _ in range(N_COMBINACIONES)]
            for c in combos:
                s = P[c].mean(axis=0)
                g, envios = meseta(y, s)
                filas.append({'mes': mes, 'modelo': modelo, 'N': n, 'ganancia': g, 'envios': envios,
                              'coincidencia': len(top(s, envios30) & top30) / envios30})

df = pd.DataFrame(filas)
df.to_csv(RES / f'combinaciones{SUFIJO}.csv', index=False)
res = (df.groupby(['modelo', 'mes', 'N'])
         .agg(ganancia_media=('ganancia', 'mean'), ganancia_desvio=('ganancia', 'std'),
              coincidencia=('coincidencia', 'mean'), envios=('envios', 'mean'))
         .reset_index())
res.to_csv(RES / f'resumen{SUFIJO}.csv', index=False)

# Regla de decisión
print(res.assign(ganancia_media=res.ganancia_media / 1e6, ganancia_desvio=res.ganancia_desvio / 1e6)
         .round(3).to_string(index=False))
for modelo, r in res.groupby('modelo'):
    ok_por_n = {}
    for n in NS:
        ok = True
        for mes, rm in r.groupby('mes'):
            fila = rm.set_index('N')
            c1 = fila.loc[n, 'ganancia_media'] >= 0.99 * fila.loc[30, 'ganancia_media']
            c2 = n == 30 or fila.loc[n, 'ganancia_desvio'] <= 0.5 * fila.loc[5, 'ganancia_desvio']
            c3 = fila.loc[n, 'coincidencia'] >= 0.95
            ok &= bool(c1 and c2 and c3)
        ok_por_n[n] = ok
    elegido = next((n for n in NS if ok_por_n[n]), None)
    print(f'{modelo}: cumple por N {ok_por_n} -> N elegido = {elegido}')
