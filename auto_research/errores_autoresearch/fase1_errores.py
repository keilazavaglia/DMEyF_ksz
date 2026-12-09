"""Fase 1: análisis exploratorio del error de la base (criterios fijados en PROMPT.md antes de correr).

Meses de estudio: 201906 y 201907 (errores reales, cada uno con su 4m) + 201903-05 (rotación de clientes).
Agosto, septiembre y octubre NO se leen.

Salidas en resultados_fase1/:
  grupos.csv            cuántos clientes hay en cada grupo por mes
  auc_condicional.csv   AUC condicional al puntaje de cada variable, por comparación y por mes
  patrones.csv          las variables que pasan el criterio de patrón
  modelo_chico.json     zona 1-15.000: modelo chico (puntaje + variables) contra el puntaje solo, y Δ ganancia simulado
  persistencia.csv      FP/TP de la lista según si ya estaban en la lista dos meses antes
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/errores_autoresearch/fase1_errores.py
"""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score

import comun as c
import variantes as v

BASE = c.DATOS / 'base'
ROT = c.DATOS / 'base_rotacion'
SALIDA = c.AQUI / 'resultados_fase1'
LISTA, ZONA = c.CORTE_LISTA, 15_000
N_TN = 15_000                     # muestra de CONTINUA debajo de la zona, por mes (solo descriptivo)
SEMILLA = 2026
ESTRATOS = 10
# Criterios (PROMPT.md)
AUC_JUNTOS, AUC_MES = 0.06, 0.04  # |AUC - 0,5| con todo junto / en junio y en julio, misma dirección
DELTA_AUC_CHICO = 0.01
COMPARACIONES = {                 # (grupo que vale 1 = el de las bajas, grupo que vale 0)
    'C1_TP_vs_FP': ('TP', 'FP'),
    'C2_FNcerca_vs_FP': ('FN_cerca', 'FP'),
    'C3_FNcerca_vs_CONTborde': ('FN_cerca', 'CONT_borde'),
}
MESES = list(c.MESES_ROTACION) + list(c.MESES_ESTUDIO)


def prediccion(m):
    return c.pred(ROT if m in c.MESES_ROTACION else BASE, m)


def armar_estudio():
    meses_df = c.leer_meses(MESES, c.HIST_MAX)
    cl = c.clases()
    rng = np.random.default_rng(SEMILLA)
    partes, conteo = [], {}
    for m in MESES:
        X = c.mod.armar_variables(meses_df, m)
        X = pd.concat([X, v.candidatas(meses_df, m, X.index)], axis=1)
        p = prediccion(m).set_index('numero_de_cliente')['prob'].reindex(X.index)
        assert not p.isna().any()
        k = cl[cl.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(X.index)
        puesto = p.rank(ascending=False, method='first')
        g = pd.Series('TN', index=X.index)
        b2, co = k == 'BAJA+2', k == 'CONTINUA'
        g[b2 & (puesto <= LISTA)] = 'TP'
        g[co & (puesto <= LISTA)] = 'FP'
        g[b2 & (puesto > LISTA) & (puesto <= ZONA)] = 'FN_cerca'
        g[b2 & (puesto > ZONA)] = 'FN_lejos'
        g[co & (puesto > LISTA) & (puesto <= ZONA)] = 'CONT_borde'
        g[(k == 'BAJA+1') & (puesto <= ZONA)] = 'BAJA1_zona'
        g[(k == 'BAJA+1') & (puesto > ZONA)] = 'BAJA1_lejos'
        conteo[m] = g.value_counts().to_dict()
        tn = g.index[g == 'TN']
        muestra = set(rng.choice(tn, size=min(N_TN, len(tn)), replace=False))
        elegir = (g != 'TN') | g.index.isin(list(muestra))
        d = X[elegir].copy()
        d['grupo'], d['mes'], d['prob'], d['puesto'] = g[elegir], m, p[elegir], puesto[elegir]
        d['score_pct'] = p.rank(pct=True)[elegir]            # puntaje como percentil dentro del mes
        partes.append(d)
    return pd.concat(partes), conteo


def auc_condicional(sub, a, cols):
    """AUC de cada columna (a = 1) dentro de estratos de puntaje, promediado pesando por pares.
    Vacío -> un escalón debajo del mínimo (como errores_4m)."""
    y = (sub['grupo'] == a).to_numpy()
    est = pd.qcut(sub['score_pct'].rank(method='first'), ESTRATOS, labels=False).to_numpy()
    M = sub[cols].to_numpy('float64')
    mins = np.nanmin(np.where(np.isnan(M), np.inf, M), axis=0)
    M = np.where(np.isnan(M), mins - 1, M)
    num, den = np.zeros(len(cols)), 0.0
    for s in range(ESTRATOS):
        sel = est == s
        n1, n0 = y[sel].sum(), (~y[sel]).sum()
        if n1 == 0 or n0 == 0:
            continue
        r = rankdata(M[sel], axis=0)
        auc = (r[y[sel]].sum(0) - n1 * (n1 + 1) / 2) / (n1 * n0)
        num += auc * n1 * n0
        den += n1 * n0
    return num / den


def parte_auc(d, cols):
    filas = []
    for nombre, (a, b) in COMPARACIONES.items():
        sub = d[d['grupo'].isin([a, b])]
        res = {'juntos': auc_condicional(sub, a, cols)}
        for m in MESES:
            s = sub[sub['mes'] == m]
            res[m] = auc_condicional(s, a, cols)
        r = pd.DataFrame({'comparacion': nombre, 'variable': cols, 'auc_juntos': res['juntos'],
                          **{f'auc_{m}': res[m] for m in MESES}})
        r['n_' + a] = int((sub['grupo'] == a).sum())
        r['n_' + b] = int((sub['grupo'] == b).sum())
        dj = r['auc_juntos'] - 0.5
        ok = dj.abs() >= AUC_JUNTOS
        for m in c.MESES_ESTUDIO:
            dm = r[f'auc_{m}'] - 0.5
            ok &= (np.sign(dm) == np.sign(dj)) & (dm.abs() >= AUC_MES)
        r['patron'] = ok
        r['fuerza'] = dj.abs()
        filas.append(r.sort_values('fuerza', ascending=False))
    return pd.concat(filas)


def meseta(prob, clase):
    return c.ev.evaluar(pd.DataFrame({'numero_de_cliente': clase.index, 'prob': prob}),
                        clase.rename('clase_ternaria').reset_index())['ganancia_meseta']


def parte_chico(d, cols):
    """Zona 1-15.000 de cada mes; objetivo BAJA+2 contra el resto. El chico usa (percentil del puntaje +
    variables). Se mide en junio y en julio entrenando con los otros meses de estudio (nunca el mismo)."""
    zona = d[d['puesto'] <= ZONA]
    params = {'objective': 'binary', 'verbosity': -1, 'num_leaves': 15, 'learning_rate': 0.05,
              'min_data_in_leaf': 100, 'feature_fraction': 0.5, 'bagging_fraction': 0.8, 'bagging_freq': 1,
              'seed': SEMILLA, 'deterministic': True, 'force_col_wise': True}
    feats = ['score_pct'] + cols
    cl = c.clases()
    out = {}
    imp_total = pd.Series(0.0, index=feats)
    for m in c.MESES_ESTUDIO:
        tr, te = zona[zona['mes'] != m], zona[zona['mes'] == m]
        ytr = (tr['grupo'].isin(['TP', 'FN_cerca'])).to_numpy().astype(int)
        yte = (te['grupo'].isin(['TP', 'FN_cerca'])).to_numpy().astype(int)
        mo = lgb.train(params, lgb.Dataset(tr[feats].to_numpy(np.float32), ytr, feature_name=feats),
                       num_boost_round=300)
        pz = mo.predict(te[feats].to_numpy(np.float32))
        imp_total += pd.Series(mo.feature_importance('gain'), index=feats)
        # Simulación de ganancia: la zona se reordena con el promedio de rangos (base, chico); el resto, igual.
        clase_m = cl[cl.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria']
        base = prediccion(m).set_index('numero_de_cliente')['prob'].reindex(clase_m.index)
        nuevo = base.copy()
        mezcla = 0.5 * pd.Series(pz, index=te.index).rank(pct=True) + 0.5 * te['prob'].rank(pct=True)
        nuevo[te.index] = 1.0 + mezcla                       # la zona queda arriba de todo el resto
        solo_chico = base.copy()
        solo_chico[te.index] = 1.0 + pd.Series(pz, index=te.index).rank(pct=True)
        out[m] = {'n_zona': len(te), 'baja2_zona': int(yte.sum()),
                  'auc_zona_puntaje': roc_auc_score(yte, te['prob']), 'auc_zona_chico': roc_auc_score(yte, pz),
                  'auc_zona_mezcla': roc_auc_score(yte, mezcla.to_numpy()),
                  'meseta_base': meseta(base.to_numpy(), clase_m),
                  'meseta_mezcla': meseta(nuevo.to_numpy(), clase_m),
                  'meseta_solo_chico': meseta(solo_chico.to_numpy(), clase_m)}
        o = out[m]
        o['delta_auc'] = o['auc_zona_chico'] - o['auc_zona_puntaje']
        o['delta_meseta_mezcla'] = o['meseta_mezcla'] - o['meseta_base']
        o['delta_meseta_solo_chico'] = o['meseta_solo_chico'] - o['meseta_base']
        print(f'chico {m}:', {k: (round(x, 4) if isinstance(x, float) else x) for k, x in o.items()}, flush=True)
    out['informacion_explotable'] = all(out[m]['delta_auc'] >= DELTA_AUC_CHICO for m in c.MESES_ESTUDIO)
    out['mezcla_gana_los_dos'] = all(out[m]['delta_meseta_mezcla'] > 0 for m in c.MESES_ESTUDIO)
    imp = (imp_total / imp_total.sum()).sort_values(ascending=False)
    return out, imp


def parte_persistencia():
    """¿Las FP de la lista ya estaban en la lista dos meses antes? (m-2 con la rotación)."""
    filas = []
    cl = c.clases()
    for m in c.MESES_ESTUDIO:
        ant = c.rp.mes_mas(m, -2)
        pa = prediccion(ant).set_index('numero_de_cliente')['prob']
        lista_ant = set(pa.rank(ascending=False, method='first').loc[lambda s: s <= LISTA].index)
        p = prediccion(m).set_index('numero_de_cliente')['prob']
        k = cl[cl.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(p.index)
        top = p.rank(ascending=False, method='first') <= LISTA
        d = pd.DataFrame({'baja2': (k == 'BAJA+2')[top], 'continua': (k == 'CONTINUA')[top],
                          'estaba': p.index[top].isin(list(lista_ant)), 'existia': p.index[top].isin(pa.index)})
        for etiqueta, sel in (('ya estaba en la lista en m-2', d['estaba']),
                              ('no estaba (pero era cliente)', ~d['estaba'] & d['existia']),
                              ('no era cliente en m-2', ~d['existia'])):
            filas.append({'mes': m, 'grupo': etiqueta, 'n': int(sel.sum()),
                          'pct_baja2': round(100 * d.loc[sel, 'baja2'].mean(), 1),
                          'pct_continua': round(100 * d.loc[sel, 'continua'].mean(), 1)})
    return pd.DataFrame(filas)


def main():
    c.utf8()
    SALIDA.mkdir(exist_ok=True)
    d, conteo = armar_estudio()
    g = pd.DataFrame(conteo).T.fillna(0).astype(int)
    g.to_csv(SALIDA / 'grupos.csv')
    print('Grupos por mes:\n', g.to_string(), flush=True)
    print('Puntaje mediano por grupo:', d.groupby('grupo')['prob'].median().round(3).to_dict(), flush=True)
    cols = [x for x in d.columns if x not in ('grupo', 'mes', 'prob', 'puesto', 'score_pct')]
    r = parte_auc(d, cols)
    r['candidata_nueva'] = ~r['variable'].isin(cols[:602])
    r.to_csv(SALIDA / 'auc_condicional.csv', index=False)
    pat = r[r['patron']]
    pat.to_csv(SALIDA / 'patrones.csv', index=False)
    for nombre in COMPARACIONES:
        rr = r[r['comparacion'] == nombre]
        print(f'\n{nombre}: {int(rr["patron"].sum())} variables pasan el criterio '
              f'(de ellas {int((rr["patron"] & rr["candidata_nueva"]).sum())} candidatas nuevas)', flush=True)
        print(rr.head(15)[['variable', 'auc_juntos'] + [f'auc_{m}' for m in MESES] + ['patron']]
              .round(3).to_string(index=False), flush=True)
        print('Candidatas nuevas:', flush=True)
        print(rr[rr['candidata_nueva']].head(10)[['variable', 'auc_juntos'] + [f'auc_{m}' for m in MESES]
                                                 + ['patron']].round(3).to_string(index=False), flush=True)
    res, imp = parte_chico(d, cols)
    imp.head(40).to_csv(SALIDA / 'modelo_chico_importancia.csv', header=['gain_pct'])
    (SALIDA / 'modelo_chico.json').write_text(json.dumps(res, indent=1, default=float), encoding='utf-8')
    print('\nModelo chico, información explotable:', res['informacion_explotable'],
          '| la mezcla gana los dos meses:', res['mezcla_gana_los_dos'], flush=True)
    print(imp.head(20).round(4).to_string(), flush=True)
    per = parte_persistencia()
    per.to_csv(SALIDA / 'persistencia.csv', index=False)
    print('\nPersistencia de la alarma:\n', per.to_string(index=False), flush=True)


if __name__ == '__main__':
    main()
