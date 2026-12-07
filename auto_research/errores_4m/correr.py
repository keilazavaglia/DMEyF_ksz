"""Análisis de errores del modelo 4m en julio, agosto y septiembre 2019 (lista de 4.100). Plan en plan.md.

Grupos por mes, con las predicciones fuera de muestra guardadas del juez (promedio de 10 semillas):
  TP = BAJA+2 dentro de la lista        FN = BAJA+2 fuera de la lista
  FP = CONTINUA dentro de la lista      TN = CONTINUA fuera de la lista (muestra de 20.000 por mes)
  (BAJA+1 dentro de la lista se cuenta aparte: el modelo las entrena como positivas.)
Variables: las 602 del 4m (originales + lags + deltas), con R1, armadas igual que en el juez.

Parte 1: FP contra TP (¿qué separa a los que están arriba?): AUC de cada variable sola, por mes y juntos.
Parte 2: FN contra TN y FN contra TP: lo mismo + un modelo chico con validación cruzada (¿se pueden separar?).
Solo exploratorio: nada de esto decide ni va al pipeline. Octubre 2019 no se lee.
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/errores_4m/correr.py
"""
import importlib.util
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
spec = importlib.util.spec_from_file_location('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
rp, mod, o4 = rc.rp, rc.mod, rc.o4

MESES = [201907, 201908, 201909]
CORTE = 4100
N_TN = 20_000                      # muestra de CONTINUA fuera de la lista, por mes
SEMILLA = 2026
# Criterios fijados antes (plan.md)
AUC_JUNTOS = 0.60                  # una variable "separa" si el AUC de los 3 meses juntos es >= 0,60
AUC_CADA_MES = 0.55                # ... y en cada mes es >= 0,55 en la misma dirección
SALIDA = AQUI / 'resultados'


def auc_dir(y, x):
    """AUC de una variable sola (vacío = un escalón debajo del mínimo). Positivo > 0,5 = más alto en y=1."""
    ok = ~np.isnan(x)
    if ok.sum() < 20 or np.unique(x[ok]).size < 2:
        return np.nan
    x = np.where(ok, x, np.nanmin(x) - 1)
    return roc_auc_score(y, x)


def armar_grupos(clases, rotas):
    necesarios = sorted({rp.mes_mas(m, -j) for m in MESES for j in range(3)})
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')
    pred = o4.pred_de(rc.REFERENCIA)          # modelo 4m guardado
    partes, resumen = [], {}
    rng = np.random.default_rng(SEMILLA)
    for m in MESES:
        X = mod.armar_variables(meses_df, m)
        p = pred(m).set_index('numero_de_cliente')['prob'].reindex(X.index)
        cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(X.index)
        en_lista = p.rank(ascending=False, method='first') <= CORTE
        g = pd.Series('otro', index=X.index)
        g[(cl == 'BAJA+2') & en_lista] = 'TP'
        g[(cl == 'BAJA+2') & ~en_lista] = 'FN'
        g[(cl == 'CONTINUA') & en_lista] = 'FP'
        g[(cl == 'CONTINUA') & ~en_lista] = 'TN'
        g[(cl == 'BAJA+1') & en_lista] = 'BAJA+1 en lista'
        resumen[m] = g.value_counts().to_dict()
        tn = g.index[g == 'TN']
        quedan = set(rng.choice(tn, size=min(N_TN, len(tn)), replace=False))
        elegir = g.isin(['TP', 'FN', 'FP']) | g.index.isin(list(quedan))
        d = X[elegir].copy()
        d['grupo'], d['mes'], d['prob'] = g[elegir], m, p[elegir]
        partes.append(d)
    return pd.concat(partes), resumen


def comparar(d, a, b, variables):
    """AUC de cada variable para separar el grupo a (=1) del b (=0), por mes y con los 3 meses juntos."""
    filas = []
    sub = d[d['grupo'].isin([a, b])]
    for v in variables:
        fila = {'variable': v}
        y = (sub['grupo'] == a).to_numpy().astype(int)
        fila['auc_juntos'] = auc_dir(y, sub[v].to_numpy('float64'))
        for m in MESES:
            s = sub[sub['mes'] == m]
            fila[f'auc_{m}'] = auc_dir((s['grupo'] == a).to_numpy().astype(int), s[v].to_numpy('float64'))
        fila[f'mediana_{a}'] = sub.loc[sub['grupo'] == a, v].median()
        fila[f'mediana_{b}'] = sub.loc[sub['grupo'] == b, v].median()
        fila[f'vacio_%_{a}'] = 100 * sub.loc[sub['grupo'] == a, v].isna().mean()
        fila[f'vacio_%_{b}'] = 100 * sub.loc[sub['grupo'] == b, v].isna().mean()
        filas.append(fila)
    r = pd.DataFrame(filas)
    fuerza = (r['auc_juntos'] - 0.5).abs() + 0.5
    meses_ok = np.ones(len(r), dtype=bool)
    for m in MESES:
        mismo_lado = np.sign(r[f'auc_{m}'] - 0.5) == np.sign(r['auc_juntos'] - 0.5)
        meses_ok &= mismo_lado & ((r[f'auc_{m}'] - 0.5).abs() + 0.5 >= AUC_CADA_MES)
    r['fuerza'] = fuerza
    r['separa'] = (fuerza >= AUC_JUNTOS) & meses_ok
    return r.sort_values('fuerza', ascending=False)


def modelo_chico(d, a, b, variables):
    """¿Se puede separar a de b? LightGBM chico, validación cruzada de 5 partes. Devuelve AUC y variables usadas.
    Como referencia, el AUC del puntaje del 4m dentro de esos mismos dos grupos."""
    sub = d[d['grupo'].isin([a, b])]
    y = (sub['grupo'] == a).to_numpy().astype(int)
    X = sub[variables].to_numpy(np.float32)
    params = {'objective': 'binary', 'verbosity': -1, 'num_leaves': 15, 'learning_rate': 0.05,
              'min_data_in_leaf': 50, 'feature_fraction': 0.5, 'seed': SEMILLA, 'deterministic': True,
              'force_col_wise': True}
    oof = np.zeros(len(y))
    gan = np.zeros(len(variables))
    for tr, va in StratifiedKFold(5, shuffle=True, random_state=SEMILLA).split(X, y):
        m = lgb.train(params, lgb.Dataset(X[tr], y[tr], feature_name=variables), num_boost_round=200)
        oof[va] = m.predict(X[va])
        gan += m.feature_importance('gain')
    imp = pd.DataFrame({'variable': variables, 'ganancia_pct': 100 * gan / gan.sum()}) \
        .sort_values('ganancia_pct', ascending=False)
    return {'auc_modelo_chico': roc_auc_score(y, oof),
            'auc_puntaje_4m': roc_auc_score(y, sub['prob'].to_numpy()),
            'n_' + a: int(y.sum()), 'n_' + b: int((1 - y).sum())}, imp


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    SALIDA.mkdir(exist_ok=True)
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    d, resumen = armar_grupos(clases, rotas)
    print('Grupos por mes:', json.dumps(resumen, indent=1), flush=True)
    variables = [c for c in d.columns if c not in ('grupo', 'mes', 'prob')]

    salida = {'grupos': resumen}
    # Puntajes: ¿qué tan parecidos son FP y TP?
    salida['prob_mediana'] = d.groupby('grupo')['prob'].median().to_dict()

    print('Parte 1: FP contra TP ...', flush=True)
    r1 = comparar(d, 'FP', 'TP', variables)
    r1.to_csv(SALIDA / 'fp_contra_tp.csv', index=False)
    salida['fp_tp_separan'] = int(r1['separa'].sum())
    print(r1.head(25).round(3).to_string(index=False), flush=True)

    print('Parte 2: FN contra TN y FN contra TP ...', flush=True)
    r2 = comparar(d, 'FN', 'TN', variables)
    r2.to_csv(SALIDA / 'fn_contra_tn.csv', index=False)
    r3 = comparar(d, 'FN', 'TP', variables)
    r3.to_csv(SALIDA / 'fn_contra_tp.csv', index=False)
    salida['fn_tn_separan'] = int(r2['separa'].sum())
    salida['fn_tp_separan'] = int(r3['separa'].sum())
    print(r2.head(20).round(3).to_string(index=False), flush=True)

    for a, b in [('FP', 'TP'), ('FN', 'TN')]:
        res, imp = modelo_chico(d, a, b, variables)
        imp.to_csv(SALIDA / f'modelo_chico_{a}_{b}.csv', index=False)
        salida[f'modelo_chico_{a}_{b}'] = res
        print(a, 'contra', b, res, flush=True)
        print(imp.head(15).round(2).to_string(index=False), flush=True)

    (SALIDA / 'resumen.json').write_text(json.dumps(salida, indent=1, ensure_ascii=False, default=float),
                                        encoding='utf-8')


if __name__ == '__main__':
    main()
