"""Variables rotas: detector de perfil + reparación R1 (mes anterior), decididos por KSZ el 03/12/2026.

Evidencia: exploratorio_2020/CONCLUSIONES.md (entradas 2 y 3) y auto_research/rotas_r1/decisiones.md
(R1 contra el 73 con la regla de 2019: mantenido, +2,1 M; en 202006-09: +3,6 M; vacío: -4,1 M).

DETECTOR (congelado, calibrado solo con 2019: exploratorio_2020/rotas_reparar/diagnostico.py)
  Una variable está rota en el mes m si el % de clientes con valor distinto de 0 (y no vacío) cae a menos
  del 2 % de su "nivel normal" = mediana de ese % en los últimos 6 meses SANOS anteriores a m, y ese nivel
  equivale a >= 1.000 clientes. Solo usa meses anteriores a m. Un mes roto no entra en el nivel normal.
  Ejemplo: mrentabilidad tiene valor en ~95 % de los clientes; si un mes llega con 0 en todos, se marca.
  Visa_delinquency vale ~1 % normalmente: su 0 habitual no dispara nada (el detector viejo contra m-1 sí
  se equivocaba con los picos de cierre de trimestre).

REPARACIÓN R1
  Cada variable rota toma el valor del mismo cliente en el mes anterior (ya reparado si también estaba
  roto: encadenado hasta 4 meses seguidos; después queda vacía). Cliente sin mes anterior: vacío.
  Se aplica a la historia ANTES de armar lags y deltas (y antes de dividir por la mediana en la sombra),
  así el mes roto y los lags/deltas de los dos meses siguientes leen el valor reparado.
  Se hace sobre los DataFrames en memoria: los archivos de historia/ no se modifican.
"""
from pathlib import Path

import numpy as np
import pandas as pd

CAIDA = 0.02
MIN_CLIENTES = 1000
VENTANA_PERFIL = 6
MAX_ENCADENADOS = 4
NO_VARIABLES = {'numero_de_cliente', 'foto_mes', 'clase_ternaria'}


def mes_mas(m, k):
    i = (m // 100) * 12 + m % 100 - 1 + k
    return (i // 12) * 100 + i % 12 + 1


def fraccion_con_valor(carpeta_historia, mes, cache_dir):
    """% de clientes con valor distinto de 0 en cada variable (se guarda en cache: cada mes se calcula una vez)."""
    cache = Path(cache_dir) / f'{mes}.csv'
    if cache.exists():
        s = pd.read_csv(cache, index_col=0)
        return s['fraccion'], int(s['n'].iloc[0])
    df = pd.read_parquet(Path(carpeta_historia) / f'{mes}.parquet')
    cols = [c for c in df.columns if c not in NO_VARIABLES]
    f = (df[cols].fillna(0) != 0).mean()
    cache.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({'fraccion': f, 'n': len(df)}).to_csv(cache)
    return f, len(df)


def detectar(carpeta_historia, meses, cache_dir):
    """{mes: [variables rotas]} para los meses dados (en orden; cada uno decide con sus anteriores)."""
    sanos, rotas = {}, {}
    for m in sorted(meses):
        f, n = fraccion_con_valor(carpeta_historia, m, cache_dir)
        rotas[m] = []
        for v, x in f.items():
            previos = sanos.setdefault(v, [])[-VENTANA_PERFIL:]
            rota = False
            if previos:
                nivel = float(np.median(previos))
                rota = x < CAIDA * nivel and nivel * n >= MIN_CLIENTES
            if rota:
                rotas[m].append(v)
            else:
                sanos[v].append(x)
    return rotas


def meses_extra_para_encadenar(necesarios, rotas, disponibles):
    """Meses anteriores al más viejo cargado que hacen falta para copiar el valor de una rota encadenada."""
    extra, m = [], min(necesarios)
    for _ in range(MAX_ENCADENADOS):
        if not rotas.get(m):
            break
        m = mes_mas(m, -1)
        if m not in disponibles:
            break
        extra.append(m)
    return extra


def reparar_r1(meses_df, rotas):
    """Repara en el lugar, del mes más viejo al más nuevo. Devuelve {mes: [variables reparadas]}."""
    hecho, seguidas = {}, {}
    for m in sorted(meses_df):
        lista = [v for v in rotas.get(m, []) if v in meses_df[m].columns]
        if not lista:
            continue
        ant = mes_mas(m, -1)
        df = meses_df[m]
        for v in lista:
            seguidas[v] = seguidas.get(v, 0) + 1 if v in rotas.get(ant, []) else 1
            if ant not in meses_df or seguidas[v] > MAX_ENCADENADOS:
                df[v] = np.nan
            else:
                df[v] = meses_df[ant][v].reindex(df.index).astype('float64')
        hecho[m] = lista
    return hecho
