"""Punto ciego del detector R1: variables que nunca se pueden marcar (nivel normal < 1.000 clientes)
y su relevancia en el modelo 4m congelado del pipeline. Descriptivo, solo 201901-201909. Plan: plan.md."""
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).parent
CRUDO = Path('C:/Users/keila/datos/pipeline_0/store/historia/crudo')
MODELOS = Path('C:/Users/keila/datos/pipeline_0/store/modelos/r4m/201906_201909_60cc27aea9')
MESES = [201901, 201902, 201903, 201904, 201905, 201906, 201907, 201908, 201909]
NO_VARIABLES = {'numero_de_cliente', 'foto_mes', 'clase_ternaria'}
MIN_CLIENTES = 1000   # el mismo umbral de ensayo_2020/rotas.py
BORDE = 3000

# 1) % de clientes con valor distinto de 0 en cada mes (vacío cuenta como 0, igual que el detector)
fracciones, clientes = {}, {}
for m in MESES:
    df = pd.read_parquet(CRUDO / f'{m}.parquet')
    cols = [c for c in df.columns if c not in NO_VARIABLES]
    fracciones[m] = (df[cols].fillna(0) != 0).mean()
    clientes[m] = len(df)
    print(m, len(df), 'clientes', flush=True)
frac = pd.DataFrame(fracciones)                     # filas: variable, columnas: mes
n_med = float(np.median(list(clientes.values())))
tabla = pd.DataFrame({
    'pct_con_valor': frac.median(axis=1) * 100,     # nivel normal (mediana de los meses)
    'pct_min': frac.min(axis=1) * 100,
    'pct_max': frac.max(axis=1) * 100,
})
# Cambio después de la primera pasada (ver conclusiones.md): transferencias recibidas y mobile app valen ~0
# en 201901-05 y >50 % desde 201906-07. La mediana de 9 meses las daba por ciegas, pero R1 mira los últimos
# 6 meses sanos, así que el grupo se arma con 201904-201909 (lo que R1 vería al entrar a 2020 está aún más arriba).
tabla['pct_9m'] = tabla['pct_con_valor']
tabla['pct_con_valor'] = frac[MESES[-6:]].median(axis=1) * 100
tabla['clientes_con_valor'] = (frac[MESES[-6:]].median(axis=1) * n_med).round().astype(int)
tabla['grupo'] = np.select(
    [tabla['clientes_con_valor'] == 0, tabla['clientes_con_valor'] < MIN_CLIENTES,
     tabla['clientes_con_valor'] < BORDE],
    ['siempre cero', 'punto ciego', 'borde'], 'visible')

# 2) Gain del 4m congelado: cada columna del modelo se asigna a su variable cruda (prefijo más largo)
crudas = sorted(tabla.index, key=len, reverse=True)
def variable_cruda(col):
    for v in crudas:
        if col == v or col.startswith(v + '_'):
            return v
    return None  # columnas calculadas que no vienen de una variable cruda

gains = []
for f in sorted(MODELOS.glob('semilla_*.txt')):
    b = lgb.Booster(model_file=str(f))
    g = pd.Series(b.feature_importance('gain'), index=b.feature_name())
    g = g.groupby(g.index.map(lambda c: variable_cruda(c) or '(otras)')).sum()
    gains.append(g / g.sum() * 100)
gain = pd.concat(gains, axis=1).fillna(0)
print('semillas:', gain.shape[1], flush=True)
tabla['gain_pct'] = gain.mean(axis=1).reindex(tabla.index).fillna(0)
tabla['gain_sd'] = gain.std(axis=1).reindex(tabla.index).fillna(0)
tabla['puesto'] = tabla['gain_pct'].rank(ascending=False, method='min').astype(int)

tabla = tabla.sort_values(['grupo', 'gain_pct'], ascending=[True, False])
tabla.to_csv(AQUI / 'resultado.csv', float_format='%.4f')

# 3) Resumen por grupo
res = tabla.groupby('grupo').agg(variables=('gain_pct', 'size'), gain_total=('gain_pct', 'sum'),
                                 mejor_puesto=('puesto', 'min'))
print('\nClientes por mes (mediana):', int(n_med))
print(res.round(3).to_string())
for gname in ['punto ciego', 'borde', 'siempre cero']:
    print(f'\n== {gname}')
    print(tabla[tabla.grupo == gname][['pct_con_valor', 'pct_9m', 'pct_min', 'pct_max', 'clientes_con_valor',
                                       'gain_pct', 'puesto']].round(3).to_string())
print('\nGain de columnas sin variable cruda:', round(float(gain.loc['(otras)'].mean()) if '(otras)' in gain.index else 0, 3))
