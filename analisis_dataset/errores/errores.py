"""Análisis de errores del modelo vigente (69): ¿qué BAJA+2 no agarra y por qué?

No entrena nada: usa predicciones ya guardadas del 69 (promedio de 5 semillas):
- 201907: auto_research/rejuicio/julio/069 (69 entrenado con 201902-05, el mismo modelo corrido un mes)
- 201908: auto_research/iteraciones/069           (69 entrenado con 201903-06)
- 201909, 201910: auto_research/iteraciones/069/test (el mismo modelo que 201908)

Corte: N = 3.921 envíos (los que el 69 eligió en 201908 = lo que haría en producción, "corte ciego").
Grupos de BAJA+2 según su puesto en el ranking del mes:
  - agarrada        : puesto <= N
  - perdida cerca   : N < puesto <= 2N   (habría entrado con un corte un poco más generoso)
  - perdida lejos   : puesto > 2N        (el modelo la ve como un cliente "normal")
Se comparan contra una muestra de CONTINUA (y contra BAJA+1 como referencia).

Para cada cliente se miran sus valores en m-2, m-1, m y m+1 (la BAJA+2 todavía está en m+1), para ver
si se "apaga" antes (lo que el modelo puede ver) o recién después (lo que el modelo no puede ver).

Uso (desde la carpeta py):  .venv/Scripts/python.exe analisis_dataset/errores/errores.py
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
PY = AQUI.parents[1]
AR = PY / 'auto_research'
DATOS = Path('C:/Users/keila/datos/competencia_02_2019.parquet')
N_CORTE = 3921
SEMILLA_MUESTRA = 1

FUENTES = {   # mes: (predicciones, clase)
    201907: (AR / 'rejuicio/julio/069/pred_201907.csv', AR / 'rejuicio/clase_201907.parquet'),
    201908: (AR / 'iteraciones/069/pred_201908.csv', AR / 'evaluacion/clase_201908.parquet'),
    201909: (AR / 'iteraciones/069/test/pred_201909.csv', AR / 'evaluacion_final/clase_201909.parquet'),
    201910: (AR / 'iteraciones/069/test/pred_201910.csv', AR / 'evaluacion_final/clase_201910.parquet'),
}
# Variables para describir a los clientes (todas originales; en todos los meses de 2019).
VARS = ['cliente_antiguedad', 'cliente_edad', 'cproductos', 'ctrx_quarter', 'mcuentas_saldo', 'mcaja_ahorro',
        'mtarjeta_visa_consumo', 'ctarjeta_visa_transacciones', 'mpayroll', 'mrentabilidad_annual',
        'active_quarter', 'Visa_delinquency', 'Visa_status', 'Master_status', 'mprestamos_personales',
        'chomebanking_transacciones', 'ccallcenter_transacciones']
ORDEN = ['agarrada', 'perdida cerca', 'perdida lejos', 'BAJA+1', 'CONTINUA']
COLORES = {'agarrada': '#2a78d6', 'perdida cerca': '#eda100', 'perdida lejos': '#eb6834',
           'BAJA+1': '#6250d6', 'CONTINUA': '#8a8984'}


def indice(m):
    return (m // 100) * 12 + m % 100


def mes_mas(m, k):
    i = indice(m) + k
    a, mm = divmod(i, 12)
    return a * 100 + mm if mm else (a - 1) * 100 + 12


def grupos_del_mes(mes):
    ruta_pred, ruta_clase = FUENTES[mes]
    df = pd.read_parquet(ruta_clase).merge(pd.read_csv(ruta_pred), on='numero_de_cliente', how='left')
    assert df['prob'].notna().all(), f'faltan predicciones en {mes}'
    df['puesto'] = df['prob'].rank(ascending=False, method='first').astype(int)
    b2 = df['clase_ternaria'] == 'BAJA+2'
    df['grupo'] = np.where(df['clase_ternaria'] == 'BAJA+1', 'BAJA+1', 'CONTINUA')
    df.loc[b2 & (df['puesto'] <= N_CORTE), 'grupo'] = 'agarrada'
    df.loc[b2 & (df['puesto'] > N_CORTE) & (df['puesto'] <= 2 * N_CORTE), 'grupo'] = 'perdida cerca'
    df.loc[b2 & (df['puesto'] > 2 * N_CORTE), 'grupo'] = 'perdida lejos'
    # De los CONTINUA alcanza una muestra (5.000 por mes) para comparar perfiles.
    cont = df[df['grupo'] == 'CONTINUA'].sample(5000, random_state=SEMILLA_MUESTRA)
    otros = df[df['grupo'] != 'CONTINUA']
    salida = pd.concat([otros, cont])
    salida['foto_mes'] = mes
    salida['n_mes'] = len(df)
    return salida


def main():
    AQUI.mkdir(exist_ok=True)
    meses = sorted(FUENTES)
    g = pd.concat([grupos_del_mes(m) for m in meses], ignore_index=True)

    # Valores de cada cliente en m-2, m-1, m y m+1 ------------------------------------------------
    datos = pd.read_parquet(DATOS, columns=['numero_de_cliente', 'foto_mes'] + VARS)
    datos = datos.set_index(['numero_de_cliente', 'foto_mes'])
    for k, suf in [(-2, '_m2'), (-1, '_m1'), (0, ''), (1, '_p1')]:
        claves = pd.MultiIndex.from_arrays([g['numero_de_cliente'], g['foto_mes'].map(lambda m: mes_mas(m, k))])
        vals = datos.reindex(claves)
        vals.columns = [c + suf for c in VARS]
        g[[c + suf for c in VARS]] = vals.to_numpy()
    g['estaba_m1'] = g['cliente_antiguedad_m1'].notna()
    g['estaba_m2'] = g['cliente_antiguedad_m2'].notna()

    # Indicadores ("segmentos" y "se apaga") ------------------------------------------------------
    g['nuevo_<12m'] = g['cliente_antiguedad'] < 12
    g['sin_historia_m2'] = ~g['estaba_m2']
    g['cobra_sueldo'] = g['mpayroll'] > 0
    g['dejo_sueldo_m2_a_m'] = (g['mpayroll_m2'] > 0) & (g['mpayroll'] <= 0)
    g['visa_mora'] = g['Visa_delinquency'] > 0
    g['tarjeta_en_cierre'] = (g['Visa_status'] > 0) | (g['Master_status'] > 0)
    g['saldo_negativo'] = g['mcuentas_saldo'] < 0
    g['sin_visa_consumo'] = ~(g['mtarjeta_visa_consumo'] > 0)
    g['ctrx_bajo_<30'] = g['ctrx_quarter'] < 30
    g['ctrx_cae_50%_m2_a_m'] = g['ctrx_quarter'] <= 0.5 * g['ctrx_quarter_m2']
    g['ctrx_cae_50%_m_a_m+1'] = g['ctrx_quarter_p1'] <= 0.5 * g['ctrx_quarter']
    g['saldo_cae_50%_m2_a_m'] = g['mcuentas_saldo'] <= 0.5 * g['mcuentas_saldo_m2']
    g['dejo_sueldo_m_a_m+1'] = (g['mpayroll'] > 0) & (~(g['mpayroll_p1'] > 0))
    g['edad_<35'] = g['cliente_edad'] < 35
    g['edad_>=60'] = g['cliente_edad'] >= 60
    g['saldo_alto_>100k'] = g['mcuentas_saldo'] > 100_000
    indicadores = ['nuevo_<12m', 'sin_historia_m2', 'cobra_sueldo', 'dejo_sueldo_m2_a_m', 'visa_mora',
                   'tarjeta_en_cierre', 'saldo_negativo', 'sin_visa_consumo', 'ctrx_bajo_<30',
                   'ctrx_cae_50%_m2_a_m', 'saldo_cae_50%_m2_a_m', 'ctrx_cae_50%_m_a_m+1',
                   'dejo_sueldo_m_a_m+1', 'edad_<35', 'edad_>=60', 'saldo_alto_>100k']

    # 1) Cuántas agarra y dónde quedan las que pierde ---------------------------------------------
    b2 = g[g['grupo'].isin(ORDEN[:3])]
    conteo = pd.crosstab(b2['foto_mes'], b2['grupo'])[ORDEN[:3]]
    conteo['BAJA+2'] = conteo.sum(axis=1)
    conteo['% agarradas'] = (100 * conteo['agarrada'] / conteo['BAJA+2']).round(1)
    conteo.loc['total'] = conteo.sum()
    conteo.loc['total', '% agarradas'] = round(100 * conteo.loc['total', 'agarrada'] / conteo.loc['total', 'BAJA+2'], 1)
    conteo.to_csv(AQUI / 'conteo_por_mes.csv')
    print(conteo.to_string())

    cortes = [0, 1000, 2000, N_CORTE, 2 * N_CORTE, 10000, 20000, 50000, 200000]
    b2 = b2.assign(tramo=pd.cut(b2['puesto'], cortes))
    tramos = b2.groupby('tramo', observed=False).agg(BAJA2=('puesto', 'size'),
                                                       prob_mediana=('prob', 'median'))
    tramos['% de las BAJA+2'] = (100 * tramos['BAJA2'] / len(b2)).round(1)
    tramos.to_csv(AQUI / 'tramos_de_puesto.csv')
    print(tramos.to_string())
    prob_corte = g.groupby('foto_mes').apply(lambda d: d.loc[d['puesto'] <= N_CORTE, 'prob'].min())
    print('prob en el corte por mes:', prob_corte.round(4).to_dict())

    # 2) Perfil por grupo: medianas e indicadores (4 meses juntos) --------------------------------
    med = g.groupby('grupo')[['cliente_antiguedad', 'cliente_edad', 'cproductos', 'ctrx_quarter',
                              'mcuentas_saldo', 'mcaja_ahorro', 'mtarjeta_visa_consumo', 'mpayroll',
                              'mrentabilidad_annual', 'prob']].median().reindex(ORDEN)
    med['clientes'] = g['grupo'].value_counts().reindex(ORDEN)
    med.round(4).to_csv(AQUI / 'medianas_por_grupo.csv')
    print(med.round(3).to_string())
    pct = (100 * g.groupby('grupo')[indicadores].mean()).reindex(ORDEN).T.round(1)
    pct.to_csv(AQUI / 'indicadores_por_grupo.csv')
    print(pct.to_string())

    # Lo mismo mes por mes, solo agarrada vs perdida lejos, para ver si el patrón se repite
    por_mes = (100 * g[g['grupo'].isin(['agarrada', 'perdida lejos'])]
               .groupby(['foto_mes', 'grupo'])[indicadores].mean()).round(1).T
    por_mes.to_csv(AQUI / 'indicadores_por_mes.csv')

    # Trayectoria: medianas de ctrx_quarter, saldo y sueldo en m-2, m-1, m, m+1
    tray = {}
    for v in ['ctrx_quarter', 'mcuentas_saldo', 'mpayroll', 'mtarjeta_visa_consumo']:
        t = g.groupby('grupo')[[v + '_m2', v + '_m1', v, v + '_p1']].median().reindex(ORDEN)
        t.columns = ['m-2', 'm-1', 'm', 'm+1']
        tray[v] = t
        t.round(1).to_csv(AQUI / f'trayectoria_{v}.csv')
        print(v); print(t.round(1).to_string())

    # 3) Gráficos ---------------------------------------------------------------------------------
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    # (a) ¿Dónde quedan las BAJA+2 en el ranking?
    fig, ax = plt.subplots(figsize=(9, 4))
    bins = np.logspace(0, np.log10(b2['puesto'].max() + 1), 50)
    ax.hist(b2['puesto'], bins=bins, color='#2a78d6')
    ax.axvline(N_CORTE, color='#0b0b0b', lw=1.5)
    ax.axvline(2 * N_CORTE, color='#0b0b0b', lw=1, ls='--')
    ax.text(N_CORTE * 1.05, ax.get_ylim()[1] * 0.92, f'corte {N_CORTE:,}'.replace(',', '.'), fontsize=9)
    ax.text(2 * N_CORTE * 1.05, ax.get_ylim()[1] * 0.80, '2 × corte', fontsize=9)
    ax.set_xscale('log')
    ax.set_xlabel('Puesto en el ranking del modelo (escala log; 1 = más probable de irse)')
    ax.set_ylabel('BAJA+2')
    ax.set_title('Dónde quedan las BAJA+2 en el ranking (201907-201910 juntos)', loc='left')
    fig.tight_layout(); fig.savefig(AQUI / 'g1_puestos.png', dpi=150); plt.close(fig)

    # (b) Trayectorias
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, (v, tit) in zip(axes, [('ctrx_quarter', 'Movimientos en 90 días'),
                                   ('mcuentas_saldo', 'Saldo total ($)'),
                                   ('mtarjeta_visa_consumo', 'Consumo Visa ($)')]):
        for grupo in ORDEN:
            ax.plot(range(4), tray[v].loc[grupo], marker='o', lw=2, ms=6, color=COLORES[grupo], label=grupo)
        ax.set_xticks(range(4), ['m-2', 'm-1', 'm\n(foto)', 'm+1'])
        ax.axvspan(2.5, 3.3, color='#8a8984', alpha=0.12)
        ax.set_title(tit, loc='left'); ax.grid(axis='y', alpha=0.25)
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle('Medianas por grupo. Zona gris = m+1, que el modelo NO ve al predecir', x=0.01, ha='left')
    fig.tight_layout(); fig.savefig(AQUI / 'g2_trayectorias.png', dpi=150); plt.close(fig)

    # (c) Indicadores: agarradas vs perdidas lejos vs CONTINUA
    sel = ['nuevo_<12m', 'sin_historia_m2', 'cobra_sueldo', 'visa_mora', 'tarjeta_en_cierre', 'saldo_negativo',
           'sin_visa_consumo', 'ctrx_bajo_<30', 'ctrx_cae_50%_m2_a_m', 'ctrx_cae_50%_m_a_m+1',
           'dejo_sueldo_m_a_m+1', 'saldo_alto_>100k']
    p = pct.loc[sel, ['agarrada', 'perdida lejos', 'CONTINUA']].iloc[::-1]
    y = np.arange(len(p))
    fig, ax = plt.subplots(figsize=(9, 6))
    for k, grupo in enumerate(['agarrada', 'perdida lejos', 'CONTINUA']):
        ax.barh(y + (1 - k) * 0.27, p[grupo], height=0.25, color=COLORES[grupo], label=grupo)
    ax.set_yticks(y, p.index); ax.set_xlabel('% de clientes del grupo')
    ax.set_title('Rasgos de las BAJA+2 agarradas, las perdidas lejos y los CONTINUA', loc='left')
    ax.legend(frameon=False, loc='lower right'); ax.grid(axis='x', alpha=0.25)
    fig.tight_layout(); fig.savefig(AQUI / 'g3_rasgos.png', dpi=150); plt.close(fig)
    print('Listo.')


if __name__ == '__main__':
    main()
