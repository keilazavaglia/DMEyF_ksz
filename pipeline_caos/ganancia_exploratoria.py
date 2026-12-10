"""EXPLORATORIO (no decide nada): ganancia a 4.100 de las listas de julio 2020 con la clase REAL de julio.

La clase de julio no la tenemos en clase: sale del crudo, por presencia en agosto y septiembre 2020
(BAJA+2 = está en julio y en agosto y no está en septiembre). Pedido de KSZ (08/12): ¿cuánto cae la ganancia
al romper ctrx_quarter (casos 48 y 66b) contra la lista real de julio?

    python pipeline_caos/ganancia_exploratoria.py
"""
from pathlib import Path

import duckdb
import pandas as pd

AQUI = Path(__file__).resolve().parent
CRUDO = 'C:/Users/keila/datos/competencia_02_crudo.csv'
LISTAS = {'real (julio sano)': AQUI.parent / 'pipeline' / 'output' / 'churn_202007.csv',
          '48: ctrx_quarter vacía (detecta y repara)': Path('C:/Users/keila/datos/pipeline_0/caos/listas/48.csv'),
          '66b: ctrx_quarter vacía sin referencia (no detecta)': Path('C:/Users/keila/datos/pipeline_0/caos/listas/66b.csv')}
GANA, COSTO = 1_072_500, 27_500

ids = duckdb.sql(f"""SELECT TRY_CAST(TRY_CAST(numero_de_cliente AS DOUBLE) AS BIGINT) AS id, CAST(foto_mes AS INTEGER) AS m
                     FROM read_csv('{CRUDO}', all_varchar=true) WHERE CAST(foto_mes AS INTEGER) IN (202007, 202008, 202009)
                  """).df()
jul, ago, sep = (set(ids.id[ids.m == m]) for m in (202007, 202008, 202009))
baja2 = {i for i in jul if i in ago and i not in sep}
print(f'Julio 2020: {len(jul):,} clientes, {len(baja2):,} BAJA+2 (clase real, exploratorio)')
for nombre, p in LISTAS.items():
    df = pd.read_csv(p)
    env = set(df.loc[df.enviar == 1, 'numero_de_cliente'])
    aciertos = len(env & baja2)
    g = aciertos * GANA - (len(env) - aciertos) * COSTO
    print(f'{nombre}: {len(env):,} envíos, {aciertos:,} BAJA+2, ganancia {g / 1e6:,.2f} M')
