"""Complemento de relaciones.py: la misma comparación, pero solo con los clientes que tienen
las DOS variables con valor distinto de 0 y no vacío.

Por qué: en la primera corrida, casi todos los pares "no lineales" eran del tipo "si no tiene
la tarjeta Master, todas las Master_* están vacías a la vez". Eso es real pero obvio. Acá se
saca ese efecto para ver si queda relación cuando los dos productos se usan.
Misma muestra (100.000 filas de 201903-201906, semilla 2026). Uso: desde py/.
"""
from itertools import combinations

import numpy as np
import pandas as pd

from relaciones import (DATOS, MESES_TRAIN, N_MUESTRA, NO_VARIABLES, SALIDA, SEMILLA_MUESTRA,
                        UMBRAL_NMI_NO_LINEAL, bins_por_cuantil, familia, nmi)

MIN_FILAS = 2000   # un par se mide si hay al menos 2.000 clientes con los dos valores

train = pd.concat([pd.read_parquet(DATOS / f'{m}.parquet') for m in MESES_TRAIN])
muestra = train.sample(n=N_MUESTRA, random_state=SEMILLA_MUESTRA)
columnas = [c for c in muestra.columns if c not in NO_VARIABLES]
X = muestra[columnas].astype('float64')
activo = (X.notna() & (X != 0)).to_numpy()
valores = X.to_numpy()

filas = []
for i, j in combinations(range(len(columnas)), 2):
    ok = activo[:, i] & activo[:, j]
    n = int(ok.sum())
    if n < MIN_FILAS:
        continue
    a, b = valores[ok, i], valores[ok, j]
    if np.unique(a).size < 3 or np.unique(b).size < 3:
        continue
    sp = pd.Series(a).rank().corr(pd.Series(b).rank())
    filas.append({'var_a': columnas[i], 'var_b': columnas[j], 'familia_a': familia(columnas[i]),
                  'familia_b': familia(columnas[j]), 'clientes_con_los_dos': n,
                  'spearman_cond': sp, 'nmi_cond': nmi(bins_por_cuantil(a), bins_por_cuantil(b))})
r = pd.DataFrame(filas)
r['no_lineal_cond'] = (r['nmi_cond'] >= UMBRAL_NMI_NO_LINEAL) & (r['spearman_cond'].abs() < 0.3)
r.sort_values('nmi_cond', ascending=False).to_csv(SALIDA / 'pares_condicional.csv', index=False)
print(len(r), 'pares medidos;', int(r['no_lineal_cond'].sum()), 'no lineales con los dos productos en uso')
print(r[r['no_lineal_cond']].sort_values('nmi_cond', ascending=False).head(25).round(2).to_string(index=False))
