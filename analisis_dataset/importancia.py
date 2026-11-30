"""Script 2 del análisis general: importancia de variables del modelo vigente (iteración 69).

El 69 no quedó guardado (vigente.py solo guarda predicciones), así que se reentrena IGUAL que en
auto_research/vigente.py (mismas funciones importadas de ahí: train 201903-06, 602 variables, peso 2
a BAJA+2, undersampling r = 0,1, 568 árboles, semillas 100-104). Lo único distinto: num_threads = 4
para no ocupar toda la PC.

Medidas:
- split: cuántas veces se usó la variable para cortar un nodo (sumado en todos los árboles).
- gain:  cuánto bajó la pérdida (log-loss) gracias a esos cortes, sumado.
- SHAP:  promedio de |aporte| de la variable a la predicción (en log-odds) de cada cliente, sobre una
         muestra de 20.000 clientes de 201908 (LightGBM lo calcula exacto con pred_contrib=True).
Las tres se promedian en las 5 semillas y se expresan en % del total.

Uso (desde la carpeta py):
  .venv/Scripts/python.exe analisis_dataset/importancia.py
"""
import json
import re
import sys
import time
from pathlib import Path

import lightgbm as lgb
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
AR = AQUI.parent / 'auto_research'
sys.path.insert(0, str(AR))
sys.path.insert(0, str(AQUI))
import vigente as v69                    # noqa: E402  (las mismas funciones del modelo vigente)
from describir import familia_de, tipo_de   # noqa: E402

SALIDAS = AQUI / 'salidas'
GRAFICOS = AQUI / 'graficos'
HILOS = 4
MES_SHAP = 201908
N_SHAP = 20_000


def base_y_parte(nombre):
    """'mcaja_ahorro_delta1' -> ('mcaja_ahorro', 'delta 1'); 'ctrx_quarter' -> ('ctrx_quarter', 'actual')."""
    m = re.match(r'^(.*)_(lag|delta)(\d)$', nombre)
    if m:
        return m.group(1), f'{m.group(2)} {m.group(3)}'
    return nombre, 'actual'


def main():
    SALIDAS.mkdir(exist_ok=True)
    GRAFICOS.mkdir(exist_ok=True)
    hp = json.loads((AR / v69.ARCHIVO_HIPERPARAMETROS).read_text())
    meses_df = v69.leer_meses(AR / 'datos', v69.meses_necesarios(v69.MESES_TRAIN + [MES_SHAP]))

    X_tr, y_tr, w_tr = [], [], []
    for m in v69.MESES_TRAIN:
        clase = meses_df[m]['clase_ternaria']
        X_tr.append(v69.armar_variables(meses_df, m))
        y_tr.append(clase.isin(v69.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(clase.to_numpy() == 'BAJA+2', v69.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    y_tr = pd.concat(y_tr)
    nombres = list(X_tr.columns)
    dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=y_tr.to_numpy(), weight=np.concatenate(w_tr),
                         feature_name=nombres,
                         params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                         free_raw_data=True).construct()
    del X_tr
    print(f'{len(nombres)} variables, {len(y_tr):,} filas de train')

    X_shap = v69.armar_variables(meses_df, MES_SHAP)[nombres]
    X_shap = X_shap.sample(n=min(N_SHAP, len(X_shap)), random_state=1).to_numpy(np.float32)

    gain = np.zeros(len(nombres)); split = np.zeros(len(nombres)); shap = np.zeros(len(nombres))
    semillas = [v69.SEMILLA_BASE + i for i in range(v69.N_SEMILLAS)]
    for s in semillas:
        t0 = time.perf_counter()
        params = v69.parametros_lgb(hp, s)
        params['num_threads'] = HILOS
        modelo = lgb.train(params, dtrain, num_boost_round=int(hp['num_arboles']))
        g = modelo.feature_importance('gain'); sp = modelo.feature_importance('split')
        contrib = modelo.predict(X_shap, pred_contrib=True)[:, :-1]     # la última columna es el valor base
        gain += g / g.sum(); split += sp / sp.sum()
        a = np.abs(contrib).mean(axis=0); shap += a / a.sum()
        print(f'semilla {s}: {time.perf_counter() - t0:.0f} s', flush=True)

    n = len(semillas)
    imp = pd.DataFrame({'variable': nombres, 'gain_pct': 100 * gain / n, 'split_pct': 100 * split / n,
                        'shap_pct': 100 * shap / n})
    imp[['original', 'parte']] = imp['variable'].apply(lambda x: pd.Series(base_y_parte(x)))
    imp['familia'] = imp['original'].map(familia_de)
    imp['tipo'] = imp['original'].map(tipo_de)
    for c in ['gain_pct', 'split_pct', 'shap_pct']:
        imp[f'rank_{c[:-4]}'] = imp[c].rank(ascending=False, method='min').astype(int)
    imp.sort_values('gain_pct', ascending=False).round(4).to_csv(SALIDAS / 'importancia_602.csv', index=False)

    medidas = ['gain_pct', 'split_pct', 'shap_pct']
    por_original = imp.groupby('original').agg(
        familia=('familia', 'first'), tipo=('tipo', 'first'), **{m: (m, 'sum') for m in medidas},
        mejor_columna=('variable', lambda s: s.loc[imp.loc[s.index, 'gain_pct'].idxmax()]))
    por_original = por_original.sort_values('gain_pct', ascending=False)
    por_original.round(3).to_csv(SALIDAS / 'importancia_por_original.csv')
    por_familia = imp.groupby('familia')[medidas].sum().sort_values('gain_pct', ascending=False)
    por_familia.round(2).to_csv(SALIDAS / 'importancia_por_familia.csv')
    por_parte = imp.groupby('parte')[medidas].sum().round(2)
    por_parte['columnas'] = imp.groupby('parte').size()
    por_parte.to_csv(SALIDAS / 'importancia_por_parte.csv')
    usadas = imp[imp['split_pct'] > 0]
    resumen = {'variables': len(nombres), 'usadas_alguna_vez': int(len(usadas)),
               'top20_gain_pct_acumulado': round(imp['gain_pct'].nlargest(20).sum(), 1),
               'spearman_gain_split': round(imp['gain_pct'].corr(imp['split_pct'], method='spearman'), 3),
               'spearman_gain_shap': round(imp['gain_pct'].corr(imp['shap_pct'], method='spearman'), 3)}
    (SALIDAS / 'importancia_resumen.json').write_text(json.dumps(resumen, indent=2))
    print(resumen)
    print(por_original.head(25).round(2).to_string())
    print(por_familia.round(1).to_string())
    print(por_parte.to_string())

    # Gráficos ---------------------------------------------------------------------------------
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    top = por_original.head(20).iloc[::-1]
    y = np.arange(len(top))
    fig, ax = plt.subplots(figsize=(10, 7))
    for k, (m, col, lab) in enumerate([('gain_pct', '#2a78d6', 'gain'), ('split_pct', '#eda100', 'split'),
                                       ('shap_pct', '#1baf7a', 'SHAP')]):
        ax.barh(y + (k - 1) * 0.27, top[m], height=0.25, color=col, label=lab)
    ax.set_yticks(y, top.index)
    ax.set_xlabel('% de la importancia total (original + sus lags y deltas)')
    ax.set_title('Top 20 variables originales del modelo 69 (orden por gain)', loc='left')
    ax.legend(frameon=False, loc='lower right')
    ax.grid(axis='x', alpha=0.25)
    fig.tight_layout()
    fig.savefig(GRAFICOS / 'importancia_top20.png', dpi=150)
    plt.close(fig)

    f = por_familia.iloc[::-1]
    y = np.arange(len(f))
    fig, ax = plt.subplots(figsize=(10, 6))
    for k, (m, col, lab) in enumerate([('gain_pct', '#2a78d6', 'gain'), ('split_pct', '#eda100', 'split'),
                                       ('shap_pct', '#1baf7a', 'SHAP')]):
        ax.barh(y + (k - 1) * 0.27, f[m], height=0.25, color=col, label=lab)
    ax.set_yticks(y, [t if len(t) < 45 else t[:42] + '...' for t in f.index])
    ax.set_xlabel('% de la importancia total')
    ax.set_title('Importancia por familia de variables (modelo 69)', loc='left')
    ax.legend(frameon=False, loc='lower right')
    ax.grid(axis='x', alpha=0.25)
    fig.tight_layout()
    fig.savefig(GRAFICOS / 'importancia_familias.png', dpi=150)
    plt.close(fig)

    curva = np.cumsum(np.sort(imp['gain_pct'].to_numpy())[::-1])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(np.arange(1, len(curva) + 1), curva, color='#2a78d6', lw=2)
    for k in [10, 50, 100]:
        ax.annotate(f'{k} columnas: {curva[k - 1]:.0f}%', (k, curva[k - 1]), textcoords='offset points',
                    xytext=(8, -12), fontsize=9)
    ax.set_xlabel('Cantidad de columnas (ordenadas por gain)')
    ax.set_ylabel('% acumulado del gain')
    ax.set_title('Concentración: pocas columnas explican casi todo el gain', loc='left')
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(GRAFICOS / 'gain_acumulado.png', dpi=150)
    plt.close(fig)
    print('Listo.')


if __name__ == '__main__':
    main()
