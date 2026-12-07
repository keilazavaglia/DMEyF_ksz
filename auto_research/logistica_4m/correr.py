"""Regresión logística: sola y promediada por rangos con el modelo 4m. Plan y regla en plan.md, fijados antes.

Por ventana del juez (julio: train 201902-05; agosto/septiembre: train 201903-06):
 1. Variables: las 50 más importantes (ganancia) de un 4m de 1 semilla entrenado en ESA ventana de train.
 2. Preparación aprendida solo con el train: indicador de vacío (si la variable tiene vacíos), vacío -> mediana,
    recorte a percentiles 1-99, montos con log con signo (sign(x) * log(1 + |x|)), estandarizar (media 0, desvío 1).
 3. C (cuánto se castigan los coeficientes, L2) elegido en validación interna: train sin el último mes -> último mes
    del train, por ganancia meseta (desempate AUC). C en {0,001; 0,01; 0,1; 1}.
 4. Logística final con todo el train y ese C. Mismo target y pesos que el 4m (BAJA+1 y BAJA+2 = 1; BAJA+2 pesa 2).
Variantes juzgadas contra el 4m guardado (10 semillas pareadas):
  logistica      = la logística sola (determinística: la misma predicción en las 10 "semillas")
  mezcla_90_10   = por semilla: 0,9 * rango(4m) + 0,1 * rango(logística)   (rango entre 0 y 1 dentro del mes)
  mezcla_80_20   = igual con 0,8 / 0,2
Además: correlación de rangos logística-4m, solapamiento de listas de 4.100, y leverage / distancia de Cook de la
logística de julio (qué clientes mueven los coeficientes).
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/logistica_4m/correr.py
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr
from sklearn.linear_model import LogisticRegression

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
spec = importlib.util.spec_from_file_location('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
o4, ts, rp, mod, ev = rc.o4, rc.ts, rc.rp, rc.mod, rc.o4.ev

SALIDA = Path('C:/Users/keila/datos/logistica_4m')
N_VARIABLES = 50
GRILLA_C = [0.001, 0.01, 0.1, 1.0]
MEZCLAS = {'mezcla_90_10': 0.1, 'mezcla_80_20': 0.2}


def es_monto(nombre):
    base = nombre.split('_lag')[0].split('_delta')[0]
    return (base.startswith('m') or base.startswith(('Visa_m', 'Master_m'))) and '_delta' not in nombre


class Preparar:
    """Todo se aprende con el train y se aplica igual a validación y predicción."""

    def fit(self, X):
        self.vacios = np.isnan(X).any(axis=0)
        self.mediana = np.nanmedian(X, axis=0)
        self.mediana = np.where(np.isnan(self.mediana), 0, self.mediana)
        Xi = np.where(np.isnan(X), self.mediana, X)
        self.p1, self.p99 = np.percentile(Xi, 1, axis=0), np.percentile(Xi, 99, axis=0)
        Z = self._forma(Xi)
        self.media, self.desvio = Z.mean(axis=0), Z.std(axis=0)
        self.desvio[self.desvio == 0] = 1
        return self

    def _forma(self, Xi):
        Z = np.clip(Xi, self.p1, self.p99)
        Z[:, self.montos] = np.sign(Z[:, self.montos]) * np.log1p(np.abs(Z[:, self.montos]))
        return Z

    def transform(self, X):
        nan = np.isnan(X)
        Xi = np.where(nan, self.mediana, X)
        Z = (self._forma(Xi) - self.media) / self.desvio
        return np.hstack([Z, nan[:, self.vacios].astype(np.float64)])


def elegir_variables(X, y, w, nombres):
    ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=False).construct()
    m = lgb.train(mod.parametros_lgb(rc.HP, 100), ds, num_boost_round=rc.ARBOLES)
    g = m.feature_importance('gain')
    orden = np.argsort(-g)[:N_VARIABLES]
    return [nombres[i] for i in orden]


def ajustar(X, y, w, nombres, elegidas, C):
    idx = [nombres.index(v) for v in elegidas]
    prep = Preparar()
    prep.montos = np.array([es_monto(v) for v in elegidas])
    Xs = X[:, idx].astype(np.float64)
    Z = prep.fit(Xs).transform(Xs)
    lr = LogisticRegression(C=C, max_iter=3000, solver='lbfgs')
    lr.fit(Z, y, sample_weight=w)
    return prep, lr, idx


def predecir(prep, lr, idx, X):
    return lr.predict_proba(prep.transform(X[:, idx].astype(np.float64)))[:, 1]


def leverage_cook(prep, lr, idx, X, y, w, nombres, elegidas):
    """Leverage (diagonal de la matriz sombrero de la logística ponderada) y distancia de Cook de cada cliente."""
    Z = prep.transform(X[:, idx].astype(np.float64))
    Z1 = np.hstack([np.ones((len(Z), 1)), Z])
    p = lr.predict_proba(Z)[:, 1]
    v = w * p * (1 - p)                                         # peso de cada cliente en la matriz de información
    info = (Z1 * v[:, None]).T @ Z1
    inv = np.linalg.pinv(info)
    h = v * np.einsum('ij,jk,ik->i', Z1, inv, Z1)
    r = (y - p) / np.sqrt(np.maximum(p * (1 - p), 1e-12))       # residuo de Pearson
    k = Z1.shape[1]
    cook = (r ** 2 / k) * h / np.maximum((1 - h) ** 2, 1e-12)
    orden = np.argsort(-cook)
    top = orden[:max(1, len(orden) // 100)]
    # qué variables tienen más extremas los clientes más influyentes (|z| medio en el top 1 %)
    zabs = np.abs(Z[top, :len(elegidas)]).mean(axis=0)
    extremas = [(elegidas[i], round(float(zabs[i]), 2)) for i in np.argsort(-zabs)[:10]]
    return {'clientes': int(len(h)), 'parametros': int(k),
            'leverage_medio': float(h.mean()), 'leverage_p99': float(np.percentile(h, 99)),
            'leverage_max': float(h.max()),
            'pct_cook_en_top_1pct': round(float(100 * cook[top].sum() / cook.sum()), 1),
            'pct_baja_en_top_1pct_cook': round(float(100 * y[top].mean()), 1),
            'pct_baja_en_total': round(float(100 * y.mean()), 2),
            'variables_extremas_top_1pct': extremas}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    SALIDA.mkdir(parents=True, exist_ok=True)
    detalle = {}
    log_pred = {}                                               # mes -> (ids, prob logística)
    for ventana, (train, meses) in ts.VENTANAS.items():
        t0 = time.perf_counter()
        # 1. variables y C con validación interna (sin el último mes del train)
        X_a, y_a, w_a, nombres, X_v = rc.leer('referencia', train[:-1], [train[-1]], clases, rotas)
        elegidas = elegir_variables(X_a, y_a, w_a, nombres)
        ids_v, Xv = X_v[train[-1]]
        cl_v = clases[clases.foto_mes == train[-1]][['numero_de_cliente', 'clase_ternaria']]
        grilla = {}
        for C in GRILLA_C:
            prep, lr, idx = ajustar(X_a, y_a, w_a, nombres, elegidas, C)
            r = ev.evaluar(pd.DataFrame({'numero_de_cliente': ids_v, 'prob': predecir(prep, lr, idx, Xv)}), cl_v)
            grilla[C] = (r['ganancia_meseta'], r['auc'])
        C = max(grilla, key=lambda c: grilla[c])
        del X_a, X_v
        # 2. variables de nuevo con la ventana completa, y logística final
        X, y, w, nombres, X_m = rc.leer('referencia', train, meses, clases, rotas)
        elegidas = elegir_variables(X, y, w, nombres)
        prep, lr, idx = ajustar(X, y, w, nombres, elegidas, C)
        for m, (ids, Xp) in X_m.items():
            log_pred[m] = (ids, predecir(prep, lr, idx, Xp))
        detalle[ventana] = {'train': train, 'C_elegido': C,
                            'grilla_validacion': {str(k): {'meseta': v[0], 'auc': v[1]} for k, v in grilla.items()},
                            'variables': elegidas,
                            'coeficientes_mayores': sorted(
                                [(n, round(float(c), 3)) for n, c in zip(
                                    elegidas + [f'vacio_{v}' for v, z in zip(elegidas, prep.vacios) if z],
                                    lr.coef_[0])], key=lambda t: -abs(t[1]))[:15]}
        if ventana == 'julio':
            detalle['leverage_cook_julio'] = leverage_cook(prep, lr, idx, X, y.astype(float), w, nombres, elegidas)
        del X
        print(f'{ventana}: C = {C}, {time.perf_counter() - t0:.0f} s', flush=True)

    # 3. Archivos con el formato del juez (10 "semillas" alineadas con las del 4m)
    for m in ts.MESES:
        ids_r, a_r = o4.leer_semillas(rc.REFERENCIA, m)
        ids_l, p_l = log_pred[m]
        assert (np.asarray(ids_l) == ids_r).all(), f'{m}: clientes distintos'
        n = len(ids_r)
        rango_l = rankdata(p_l) / n
        salidas = {'logistica': np.tile(p_l, (len(a_r), 1))}
        for nombre, a in MEZCLAS.items():
            salidas[nombre] = np.array([(1 - a) * rankdata(f) / n + a * rango_l for f in a_r])
        for nombre, arr in salidas.items():
            (SALIDA / nombre).mkdir(exist_ok=True)
            np.save(SALIDA / nombre / f'semillas_{m}.npy', arr)
            pd.Series(ids_r).to_csv(SALIDA / nombre / f'clientes_{m}.csv', index=False)
        # parecido entre la logística y el 4m
        p_r = a_r.mean(axis=0)
        c = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(ids_r)
        top_l = rankdata(-p_l, method='ordinal') <= 4100
        top_r = rankdata(-p_r, method='ordinal') <= 4100
        b2 = (c == 'BAJA+2').to_numpy()
        detalle[f'parecido_{m}'] = {
            'spearman_logistica_4m': round(float(spearmanr(p_l, p_r).statistic), 3),
            'solapamiento_listas_4100_pct': round(float(100 * (top_l & top_r).sum() / 4100), 1),
            'baja2_solo_logistica': int((b2 & top_l & ~top_r).sum()),
            'baja2_solo_4m': int((b2 & top_r & ~top_l).sum()),
            'baja2_en_las_dos': int((b2 & top_l & top_r).sum())}

    resultados = {'detalle': detalle}
    for nombre in ['logistica', *MEZCLAS]:
        f = o4.informe(f'{nombre} contra modelo 4m', SALIDA / nombre, rc.REFERENCIA, clases)
        resultados[nombre] = f
        por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
        print(f'{nombre}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
              f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f}',
              flush=True)
    (AQUI / 'resultado.json').write_text(json.dumps(resultados, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    print(json.dumps({k: v for k, v in detalle.items() if k.startswith(('parecido', 'leverage'))},
                     indent=1, ensure_ascii=False, default=float), flush=True)


if __name__ == '__main__':
    main()
