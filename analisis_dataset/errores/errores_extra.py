"""Chequeos baratos que siguen al análisis de errores (no entrena nada).

A) Mayores de 60 entre las BAJA+2 perdidas: ¿pueden ser fallecimientos?
   - ¿Vuelven a aparecer después de irse? (se mira C:/Users/keila/datos/competencia_02_crudo.csv, solo cliente y mes)
   - ¿Se cortan de golpe en m+1 (todo a cero) sin caída previa?
B) H1 "fuga de plata": ¿las salidas de dinero relativas al saldo separan BAJA+2 entre los clientes que el
   69 NO manda (puesto > 3.921)? Se mide:
   - tasa de BAJA+2 en los 1.000 primeros por variable (por mes) contra el equilibrio de 2,5 %;
   - AUC dentro de deciles de la probabilidad del 69 (información NUEVA respecto del modelo: si da ~0,5,
     el modelo ya sabe lo que dice la variable).
   La dirección de cada variable se fija ANTES de mirar (más salida = más riesgo; más caída = más riesgo).
C) H4: ¿los modelos de clusters (c01-c06) agarran más perdidas lejos que el 69? Solo julio y septiembre
   (octubre no se usó en esa prueba y no se mira).

Uso (desde py):  .venv/Scripts/python.exe analisis_dataset/errores/errores_extra.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.csv as pacsv
import pyarrow as pa

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import errores as E                       # noqa: E402  (mismas fuentes, corte y grupos)

PY = E.PY
EQUILIBRIO = 27_500 / (1_072_500 + 27_500)


def auc(y, s):
    r = pd.Series(s).rank(method='average').to_numpy()
    p = int(y.sum()); n = len(y) - p
    if p == 0 or n == 0:
        return np.nan
    return float((r[y == 1].sum() - p * (p + 1) / 2) / (p * n))


def ranking_completo(mes, pred=None):
    ruta_pred, ruta_clase = E.FUENTES[mes]
    df = pd.read_parquet(ruta_clase).merge(pd.read_csv(pred or ruta_pred), on='numero_de_cliente')
    df['puesto'] = df['prob'].rank(ascending=False, method='first').astype(int)
    df['foto_mes'] = mes
    return df


# ---------------------------------------------------------------------------------------------
# A) Mayores de 60
# ---------------------------------------------------------------------------------------------
def parte_a():
    print('\n=== A) Mayores de 60 ===')
    g = E.grupos_del_mes  # reutiliza la definición de grupos
    grupos = pd.concat([g(m) for m in sorted(E.FUENTES)], ignore_index=True)
    b2 = grupos[grupos['grupo'].isin(['agarrada', 'perdida cerca', 'perdida lejos'])].copy()

    # ¿Vuelven? Presencia en todos los meses del crudo (solo dos columnas).
    tabla = pacsv.read_csv('C:/Users/keila/datos/competencia_02_crudo.csv', convert_options=pacsv.ConvertOptions(
        include_columns=['numero_de_cliente', 'foto_mes'],
        column_types={'numero_de_cliente': pa.float64(), 'foto_mes': pa.float64()}))
    pres = tabla.to_pandas().astype('int64')
    ultimo_mes = int(pres['foto_mes'].max())
    print('Meses en el crudo:', int(pres['foto_mes'].min()), 'a', ultimo_mes)
    pres = pres[pres['numero_de_cliente'].isin(b2['numero_de_cliente'])]
    meses_cli = pres.groupby('numero_de_cliente')['foto_mes'].apply(np.array)

    def vuelve(fila):
        meses = meses_cli.get(fila['numero_de_cliente'], np.array([]))
        return bool((meses > E.mes_mas(fila['foto_mes'], 1)).any())   # aparece en m+2 o después
    b2['vuelve'] = b2.apply(vuelve, axis=1)

    # Datos de m y m+1 para ver el corte
    vars_ = ['cliente_edad', 'ctrx_quarter', 'mtarjeta_visa_consumo', 'mpayroll', 'mcuentas_saldo',
             'chomebanking_transacciones', 'Visa_status']
    datos = pd.read_parquet(E.DATOS, columns=['numero_de_cliente', 'foto_mes'] + vars_).set_index(
        ['numero_de_cliente', 'foto_mes'])
    for k, suf in [(-2, '_m2'), (0, ''), (1, '_p1')]:
        idx = pd.MultiIndex.from_arrays([b2['numero_de_cliente'], b2['foto_mes'].map(lambda m: E.mes_mas(m, k))])
        v = datos.reindex(idx); v.columns = [c + suf for c in vars_]
        b2[[c + suf for c in vars_]] = v.to_numpy()
    b2['franja_edad'] = pd.cut(b2['cliente_edad'], [0, 34, 59, 69, 200], labels=['<35', '35-59', '60-69', '70+'])
    # "Corte total en m+1": sin movimientos nuevos en el trimestre que crezcan y sin consumo Visa
    b2['ctrx_cae_50%_m_a_m+1'] = b2['ctrx_quarter_p1'] <= 0.5 * b2['ctrx_quarter']
    b2['visa_a_cero_m+1'] = (b2['mtarjeta_visa_consumo'] > 0) & ~(b2['mtarjeta_visa_consumo_p1'] > 0)
    b2['sin_caida_previa'] = b2['ctrx_quarter'] >= 0.8 * b2['ctrx_quarter_m2']
    b2['sueldo_se_corta_m+1'] = (b2['mpayroll'] > 0) & ~(b2['mpayroll_p1'] > 0)

    edad = pd.crosstab(b2['grupo'], b2['franja_edad'], normalize='index').mul(100).round(1)
    edad['n'] = b2['grupo'].value_counts()
    edad.to_csv(AQUI / 'extra_A_edad_por_grupo.csv')
    print(edad.to_string())
    cols = ['vuelve', 'sin_caida_previa', 'ctrx_cae_50%_m_a_m+1', 'visa_a_cero_m+1', 'sueldo_se_corta_m+1']
    r = b2.groupby(['grupo', 'franja_edad'], observed=True)[cols].mean().mul(100).round(1)
    r['n'] = b2.groupby(['grupo', 'franja_edad'], observed=True).size()
    r.to_csv(AQUI / 'extra_A_rasgos_por_edad.csv')
    print(r.to_string())
    lejos = b2[b2['grupo'] == 'perdida lejos']
    print('Edad de las perdidas lejos: percentiles', lejos['cliente_edad'].quantile([.1, .25, .5, .75, .9]).to_dict())
    print('Edad de las agarradas: percentiles',
          b2.loc[b2['grupo'] == 'agarrada', 'cliente_edad'].quantile([.1, .25, .5, .75, .9]).to_dict())


# ---------------------------------------------------------------------------------------------
# B) H1 fuga de plata
# ---------------------------------------------------------------------------------------------
def parte_b():
    print('\n=== B) H1 fuga de plata (entre los NO enviados) ===')
    cols = ['mcuentas_saldo', 'mtransferencias_emitidas', 'mextraccion_autoservicio', 'mforex_buy',
            'mcaja_ahorro_dolares', 'mplazo_fijo_pesos', 'mplazo_fijo_dolares', 'minversion1_pesos',
            'mcaja_ahorro', 'mpayroll']
    meses = sorted(E.FUENTES)
    datos = pd.read_parquet(E.DATOS, columns=['numero_de_cliente', 'foto_mes'] + cols)
    datos = datos[datos['foto_mes'].isin(meses + [E.mes_mas(m, -1) for m in meses])].set_index(
        ['numero_de_cliente', 'foto_mes'])
    partes = []
    for m in meses:
        df = ranking_completo(m)
        df = df[df['puesto'] > E.N_CORTE].copy()          # los que el 69 NO manda
        for k, suf in [(0, ''), (-1, '_m1')]:
            idx = pd.MultiIndex.from_arrays([df['numero_de_cliente'], [E.mes_mas(m, k)] * len(df)])
            v = datos.reindex(idx); v.columns = [c + suf for c in cols]
            df[[c + suf for c in cols]] = v.to_numpy()
        partes.append(df)
    d = pd.concat(partes, ignore_index=True)
    d['y'] = (d['clase_ternaria'] == 'BAJA+2').astype(int)
    base = np.maximum(d['mcuentas_saldo_m1'].fillna(0), 1000)
    pf = d[['mplazo_fijo_pesos', 'mplazo_fijo_dolares', 'minversion1_pesos']].fillna(0).sum(axis=1)
    pf1 = d[['mplazo_fijo_pesos_m1', 'mplazo_fijo_dolares_m1', 'minversion1_pesos_m1']].fillna(0).sum(axis=1)

    def caida(actual, anterior):
        """Caída relativa (positiva = bajó), solo si antes había algo; si no, 0."""
        ant = anterior.fillna(0); act = actual.fillna(0)
        return np.where(ant > 1000, (ant - act) / ant, 0.0)

    feats = {   # todas orientadas: más alto = más riesgo (fijado antes de mirar)
        'transferencias_emitidas / saldo m-1': d['mtransferencias_emitidas'].fillna(0) / base,
        'extracciones / saldo m-1': d['mextraccion_autoservicio'].fillna(0) / base,
        'compra de dólares / saldo m-1': d['mforex_buy'].fillna(0) / base,
        'salida total / saldo m-1': (d['mtransferencias_emitidas'].fillna(0) + d['mextraccion_autoservicio'].fillna(0)
                                     + d['mforex_buy'].fillna(0)) / base,
        'caída caja de ahorro en dólares m-1 a m': caida(d['mcaja_ahorro_dolares'], d['mcaja_ahorro_dolares_m1']),
        'caída plazo fijo + inversiones m-1 a m': caida(pf, pf1),
        # Referencias: lo que el modelo YA tiene (delta relativo del saldo y de la caja de ahorro)
        '(ref, ya en el modelo) caída saldo total m-1 a m': caida(d['mcuentas_saldo'], d['mcuentas_saldo_m1']),
        '(ref, ya en el modelo) caída caja de ahorro m-1 a m': caida(d['mcaja_ahorro'], d['mcaja_ahorro_m1']),
        '(ref) probabilidad del 69': d['prob'],
    }
    d['decil_prob'] = d.groupby('foto_mes')['prob'].transform(lambda s: pd.qcut(s.rank(method='first'), 10, labels=False))
    filas = []
    for nombre, f in feats.items():
        d['_f'] = np.asarray(f, dtype=float)
        top = d.sort_values('_f', ascending=False).groupby('foto_mes').head(1000)
        dentro = [auc(g['y'].to_numpy(), g['_f'].to_numpy()) for _, g in d.groupby(['foto_mes', 'decil_prob'])]
        pesos = d.groupby(['foto_mes', 'decil_prob'])['y'].sum().to_numpy()
        filas.append({'variable': nombre,
                      'AUC (no enviados)': round(auc(d['y'].to_numpy(), d['_f'].to_numpy()), 3),
                      'AUC dentro de deciles de prob (info nueva)': round(float(np.nansum(np.array(dentro) * pesos) / pesos.sum()), 3),
                      'BAJA+2 en top 1000/mes': int(top['y'].sum()),
                      '% BAJA+2 en top 1000/mes': round(100 * top['y'].mean(), 2),
                      '% clientes con valor > 0': round(100 * (d['_f'] > 0).mean(), 1)})
    res = pd.DataFrame(filas)
    res.to_csv(AQUI / 'extra_B_h1.csv', index=False)
    print(f'No enviados (4 meses): {len(d):,} clientes, {d["y"].sum()} BAJA+2 ({100 * d["y"].mean():.2f} %). '
          f'Equilibrio: {100 * EQUILIBRIO:.2f} %')
    print(res.to_string(index=False))

    # ¿Y sacar plata entre las perdidas lejos con saldo alto? (perfil, no decisión)
    d['salida_total'] = np.asarray(feats['salida total / saldo m-1'])
    d['grupo'] = np.where(d['y'] == 0, 'no BAJA+2', np.where(d['puesto'] <= 2 * E.N_CORTE, 'perdida cerca', 'perdida lejos'))
    perfil = d.groupby('grupo')['salida_total'].describe(percentiles=[.5, .75, .9]).round(3)
    perfil.to_csv(AQUI / 'extra_B_salida_por_grupo.csv')
    print(perfil.to_string())


# ---------------------------------------------------------------------------------------------
# C) H4 clusters: ¿agarran más perdidas lejos?
# ---------------------------------------------------------------------------------------------
def parte_c():
    print('\n=== C) H4: modelos de clusters vs 69 (julio y septiembre) ===')
    AR = E.AR
    modelos = {'69': {201907: AR / 'rejuicio/julio/069/pred_201907.csv',
                      201909: AR / 'iteraciones/069/test/pred_201909.csv'}}
    for c in ['c01', 'c02', 'c03', 'c04', 'c05', 'c06']:
        modelos[c] = {201907: AR / f'clusters/iteraciones/{c}/julio/pred_201907.csv',
                      201909: AR / f'clusters/iteraciones/{c}/sep_oct/pred_201909.csv'}
    sueldo = pd.read_parquet(E.DATOS, columns=['numero_de_cliente', 'foto_mes', 'mpayroll'])
    sueldo = sueldo[sueldo['foto_mes'].isin([201907, 201909])]
    filas = []
    for nombre, rutas in modelos.items():
        for mes, ruta in rutas.items():
            if not ruta.exists():
                print('falta', ruta); continue
            df = ranking_completo(mes, ruta).merge(sueldo, on=['numero_de_cliente', 'foto_mes'], how='left')
            b2 = df[df['clase_ternaria'] == 'BAJA+2']
            lejos = b2['puesto'] > 2 * E.N_CORTE
            filas.append({'modelo': nombre, 'mes': mes, 'agarradas': int((b2['puesto'] <= E.N_CORTE).sum()),
                          'perdidas lejos': int(lejos.sum()),
                          'perdidas lejos que cobran sueldo': int((lejos & (b2['mpayroll'] > 0)).sum())})
    res = pd.DataFrame(filas).pivot(index='modelo', columns='mes')
    res.to_csv(AQUI / 'extra_C_h4.csv')
    print(res.to_string())


if __name__ == '__main__':
    parte_b()
    parte_c()
    parte_a()
