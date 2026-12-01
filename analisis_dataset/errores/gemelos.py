"""¿Hay algo que distinga a las BAJA+2 "perdidas lejos" de CONTINUA con el mismo perfil? (no entrena)

Diseño (fijado ANTES de mirar resultados):
- Casos: las 790 BAJA+2 perdidas lejos (puesto > 2 × 3.921) del 69 en 201907-201910.
- Controles "gemelos": CONTINUA del MISMO mes, también fuera del envío (puesto > 2 × 3.921), con el mismo
  "cobra sueldo sí/no", y los 5 vecinos más cercanos en el perfil (rangos percentiles de ctrx_quarter,
  mcuentas_saldo, mpayroll, cliente_edad, cliente_antiguedad). Con reposición.
- Variables: las 152 originales en m, y sus cambios m − (m-1) y m − (m-2)  → 456 comparaciones.
- Medidas por variable: AUC univariado caso vs gemelos (0,5 = no distingue) y diferencia estandarizada (d).
- Umbral para marcar una variable (fijado antes): |AUC − 0,5| ≥ 0,05 Y |d| ≥ 0,2 Y el mismo signo del AUC
  en al menos 3 de los 4 meses. Con 790 casos el error estándar del AUC es ~0,012, así que 0,05 son ~4 EE:
  entre 456 pruebas, por azar se esperaría ~0 variables marcadas.
- Para las marcadas: ¿sirve para mandar estímulo? Tasa de BAJA+2 entre TODOS los no enviados que tienen el
  rasgo (contra el 2,5 % de equilibrio).
Uso (desde py):  .venv/Scripts/python.exe analisis_dataset/errores/gemelos.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import errores as E                     # noqa: E402

PERFIL = ['ctrx_quarter', 'mcuentas_saldo', 'mpayroll', 'cliente_edad', 'cliente_antiguedad']
K = 5
UMBRAL_AUC, UMBRAL_D, MESES_MIN = 0.05, 0.2, 3


def auc(y, s):
    ok = ~np.isnan(s)
    y, s = y[ok], s[ok]
    p = int(y.sum()); n = len(y) - p
    if p < 20 or n < 20:
        return np.nan
    r = pd.Series(s).rank(method='average').to_numpy()
    return float((r[y == 1].sum() - p * (p + 1) / 2) / (p * n))


def main():
    meses = sorted(E.FUENTES)
    todo = pd.read_parquet(E.DATOS)
    todo = todo[todo['foto_mes'].isin(meses + [E.mes_mas(m, -k) for m in meses for k in (1, 2)])]
    variables = [c for c in todo.columns if c not in ('numero_de_cliente', 'foto_mes', 'clase_ternaria')]
    todo = todo.set_index(['numero_de_cliente', 'foto_mes'])[variables].astype('float64')

    casos_ctrl, no_enviados = [], []
    rng = np.random.default_rng(1)
    for m in meses:
        ruta_pred, ruta_clase = E.FUENTES[m]
        df = pd.read_parquet(ruta_clase).merge(pd.read_csv(ruta_pred), on='numero_de_cliente')
        df['puesto'] = df['prob'].rank(ascending=False, method='first').astype(int)
        df['foto_mes'] = m
        actual = todo.reindex(pd.MultiIndex.from_arrays([df['numero_de_cliente'], [m] * len(df)]))
        df[variables] = actual.to_numpy()
        for k in (1, 2):
            ant = todo.reindex(pd.MultiIndex.from_arrays([df['numero_de_cliente'], [E.mes_mas(m, -k)] * len(df)]))
            df[[f'{v}__cambio{k}' for v in variables]] = actual.to_numpy() - ant.to_numpy()
        no_env = df[df['puesto'] > E.N_CORTE].copy()
        no_enviados.append(no_env)
        lejos = df[df['puesto'] > 2 * E.N_CORTE]
        casos = lejos[lejos['clase_ternaria'] == 'BAJA+2'].copy()
        cont = lejos[lejos['clase_ternaria'] == 'CONTINUA']
        # Perfil en rangos percentiles (calculados en el mes) para que todas las variables pesen parecido
        pr = lejos[PERFIL].rank(pct=True).fillna(0.5)
        for sueldo in (True, False):
            c_idx = casos.index[(casos['mpayroll'] > 0) == sueldo]
            k_idx = cont.index[(cont['mpayroll'] > 0) == sueldo]
            if len(c_idx) == 0:
                continue
            nn = NearestNeighbors(n_neighbors=K).fit(pr.loc[k_idx].to_numpy())
            _, vecinos = nn.kneighbors(pr.loc[c_idx].to_numpy())
            elegidos = k_idx[vecinos.ravel()]
            casos_ctrl.append(casos.loc[c_idx].assign(y=1))
            casos_ctrl.append(cont.loc[elegidos].assign(y=0))
    d = pd.concat(casos_ctrl, ignore_index=True)
    ne = pd.concat(no_enviados, ignore_index=True)
    ne['y'] = (ne['clase_ternaria'] == 'BAJA+2').astype(int)
    print(f'Casos: {int(d["y"].sum())}, gemelos: {int((d["y"] == 0).sum())}')

    # Balance del emparejamiento (deberían quedar parecidos en el perfil)
    bal = d.groupby('y')[PERFIL + ['cproductos', 'prob']].median().T
    bal.columns = ['gemelos CONTINUA', 'perdidas lejos']
    bal.round(3).to_csv(AQUI / 'gemelos_balance.csv')
    print(bal.round(3).to_string())

    cols = variables + [f'{v}__cambio{k}' for k in (1, 2) for v in variables]
    y = d['y'].to_numpy()
    filas = []
    for c in cols:
        s = d[c].to_numpy(dtype=float)
        a = auc(y, s)
        if np.isnan(a):
            continue
        sc, sk = s[y == 1], s[y == 0]
        sd = np.nanstd(s)
        dd = (np.nanmean(sc) - np.nanmean(sk)) / sd if sd > 0 else 0.0
        signos = []
        for m in meses:
            mm = (d['foto_mes'] == m).to_numpy()
            am = auc(y[mm], s[mm])
            signos.append(np.sign(am - 0.5) if not np.isnan(am) else 0)
        mismos = int(sum(1 for x in signos if x == np.sign(a - 0.5)))
        filas.append({'variable': c, 'AUC': round(a, 3), 'd': round(dd, 3),
                      'meses_mismo_signo': mismos,
                      'mediana_perdidas': np.nanmedian(sc), 'mediana_gemelos': np.nanmedian(sk),
                      '% no cero perdidas': round(100 * np.nanmean(sc != 0), 1),
                      '% no cero gemelos': round(100 * np.nanmean(sk != 0), 1)})
    res = pd.DataFrame(filas)
    res['dist'] = (res['AUC'] - 0.5).abs()
    res['marcada'] = (res['dist'] >= UMBRAL_AUC) & (res['d'].abs() >= UMBRAL_D) & (res['meses_mismo_signo'] >= MESES_MIN)
    res = res.sort_values('dist', ascending=False)
    res.to_csv(AQUI / 'gemelos_todas.csv', index=False)
    print(f'Comparaciones: {len(res)}. Marcadas: {int(res["marcada"].sum())}')
    print('Top 25 por |AUC - 0,5|:')
    print(res.head(25).drop(columns='dist').to_string(index=False))

    # Para las marcadas (o, si no hay, las 10 más fuertes): tasa de BAJA+2 en los no enviados con el rasgo
    revisar = res[res['marcada']] if res['marcada'].any() else res.head(10)
    filas = []
    for _, r in revisar.iterrows():
        s = ne[r['variable']].to_numpy(dtype=float)
        mayor = r['AUC'] > 0.5
        # "Tener el rasgo" = estar en el 5 % más extremo en la dirección que encontró el emparejamiento
        q = np.nanquantile(s, 0.95 if mayor else 0.05)
        sel = (s >= q) if mayor else (s <= q)
        if sel.mean() > 0.2:                    # variable con muchos empates (ej. 0/1)
            sel = (s > q) if mayor else (s < q)
        filas.append({'variable': r['variable'], 'direccion': 'alto' if mayor else 'bajo',
                      'clientes no enviados con el rasgo': int(sel.sum()),
                      'BAJA+2 entre ellos': int(ne.loc[sel, 'y'].sum()),
                      '% BAJA+2': round(100 * ne.loc[sel, 'y'].mean(), 2) if sel.sum() else np.nan})
    util = pd.DataFrame(filas)
    util.to_csv(AQUI / 'gemelos_utilidad.csv', index=False)
    print(f'Tasa base en no enviados: {100 * ne["y"].mean():.2f} %; equilibrio 2,50 %')
    print(util.to_string(index=False))


if __name__ == '__main__':
    main()
