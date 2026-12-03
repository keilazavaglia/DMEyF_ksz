"""Fase 0: qué variables marca como "rotas" cada versión del detector, mes por mes (201901-202009).

No entrena nada ni mira la clase ni la ganancia: solo cuenta, para cada variable y mes, qué parte de los
clientes tiene un valor distinto de 0 (y no vacío). Compara tres detectores:
  - actual   : el del ensayo 2020: en m TODA la variable es 0/vacía y en m-1 no.
  - m-1      : "casi toda": en m al menos 95 % en 0/vacío, los clientes con valor cayeron a menos del 20 %
               de los de m-1, y en m-1 había al menos 1.000 clientes con valor.
  - perfil   : el % con valor en m cae a menos del 20 % de su "nivel normal" = mediana del % con valor en
               los últimos 6 meses SANOS anteriores a m (sanos = no marcados por este mismo detector), y ese
               nivel equivale a al menos 1.000 clientes. Solo usa meses anteriores a m.

Uso (desde py):  .venv/Scripts/python.exe exploratorio_2020/rotas_reparar/diagnostico.py
Salida: exploratorio_2020/rotas_reparar/diagnostico_v2.csv y un resumen por pantalla.
"""
from pathlib import Path

import numpy as np
import pandas as pd

HISTORIA = Path('C:/Users/keila/datos/ensayo_2020/pipeline/historia')
SALIDA = Path(__file__).resolve().parent / 'diagnostico_v2.csv'
NO_VARIABLES = {'numero_de_cliente', 'foto_mes', 'clase_ternaria'}

CAIDA = 0.20        # detector m-1
CAIDA_PERFIL = 0.02  # perfil: con valor < 2 % de su nivel normal (las roturas reales caen a 0 exacto)
MIN_CLIENTES = 1000  # detector m-1
MIN_PERFIL = 200     # perfil: nivel normal de al menos 200 clientes (incluye cheques rechazados)
CASI_TODA = 0.95     # detector m-1: al menos 95 % en 0 o vacío
VENTANA_PERFIL = 6   # meses sanos para el nivel normal

# 1) Por cada mes: cuántos clientes hay y qué fracción tiene valor distinto de 0 en cada variable.
meses = sorted(int(p.stem) for p in HISTORIA.glob('*.parquet'))
fraccion, clientes = {}, {}
for m in meses:
    df = pd.read_parquet(HISTORIA / f'{m}.parquet')
    cols = [c for c in df.columns if c not in NO_VARIABLES]
    num = df[cols].apply(pd.to_numeric, errors='coerce')          # por si alguna vino como texto
    fraccion[m] = (num.fillna(0) != 0).mean()                       # fracción con valor (no 0 ni vacío)
    clientes[m] = len(df)
F = pd.DataFrame(fraccion)                                          # filas = variables, columnas = meses

# 2) Aplicar los tres detectores.
filas = []
sanos = {v: [] for v in F.index}           # historia de meses sanos de cada variable (detector perfil)
for i, m in enumerate(meses):
    for v in F.index:
        f, n = F.at[v, m], clientes[m]
        actual = rota_m1 = rota_perfil = False
        f_ant = nivel = np.nan
        if i > 0:
            ant = meses[i - 1]
            f_ant = F.at[v, ant]
            actual = (f == 0) and (f_ant > 0)
            rota_m1 = (1 - f >= CASI_TODA) and (f < CAIDA * f_ant) and (f_ant * clientes[ant] >= MIN_CLIENTES)
        previos = sanos[v][-VENTANA_PERFIL:]
        if previos:
            nivel = float(np.median(previos))
            rota_perfil = (f < CAIDA_PERFIL * nivel) and (nivel * n >= MIN_PERFIL)
        if not rota_perfil:
            sanos[v].append(f)              # un mes roto no entra en el nivel normal
        if actual or rota_m1 or rota_perfil:
            filas.append({'mes': m, 'variable': v, 'pct_con_valor': round(100 * f, 3),
                          'pct_con_valor_mes_anterior': round(100 * f_ant, 3),
                          'nivel_normal_pct': round(100 * nivel, 3),
                          'actual': actual, 'm_1': rota_m1, 'perfil': rota_perfil})

res = pd.DataFrame(filas)
res.to_csv(SALIDA, index=False)

# 3) Resumen: cuántas marca cada detector por mes, y las diferencias entre m-1 y perfil.
pd.set_option('display.width', 200, 'display.max_rows', 500)
print('Cantidad de variables marcadas por mes:')
print(res.groupby('mes')[['actual', 'm_1', 'perfil']].sum().astype(int).to_string())
print('\nMarcadas por un detector y no por el otro (m-1 contra perfil):')
dif = res[res['m_1'] != res['perfil']]
print(dif.to_string(index=False) if len(dif) else '  ninguna')
