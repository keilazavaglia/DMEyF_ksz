"""Descriptivo antes de correr la prueba: en el borde de la lista (TP contra FP, jul-sep 2019, lista 4.100),
¿cuánto separa deuda_trx sola, comparada con sus partes y con el puntaje del 4m? La variante ya está fijada."""
import importlib.util, sys
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
sys.stdout.reconfigure(encoding='utf-8')
AQUI = Path(__file__).resolve().parent
def cargar(n, r):
    s = importlib.util.spec_from_file_location(n, r); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
er = cargar('errores_4m', AQUI.parent / 'errores_4m' / 'correr.py')
dt = cargar('deuda_trx', AQUI / 'correr.py')
sd = cargar('saldo_deuda', AQUI.parent / 'saldo_deuda_4m' / 'correr.py')
rc, rp, o4 = er.rc, er.rp, er.o4
rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
clases = rc.ri.clases_2019()
meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in er.MESES}
rp.reparar(meses_df, rotas, 'R1')
filas = []
for m in er.MESES:
    p = o4.pred_de(rc.REFERENCIA)(m).set_index('numero_de_cliente')['prob']
    cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(p.index)
    lista = p.rank(ascending=False, method='first') <= er.CORTE
    idx = p.index[lista & cl.isin(['BAJA+2', 'CONTINUA'])]
    d = meses_df[m].reindex(idx)
    pos = lambda c: d[c].astype('float64').fillna(0).clip(lower=0)
    deuda = (-d['mcuenta_corriente'].astype('float64')).clip(lower=0) + pos('Visa_msaldototal') + pos('Master_msaldototal')
    filas.append(pd.DataFrame({'mes': m, 'y': (cl.reindex(idx) == 'BAJA+2').astype(int), 'prob': p.reindex(idx),
                               'deuda': deuda, 'ctrx_quarter': d['ctrx_quarter'].astype('float64'),
                               'prop_deuda': sd.prop_deuda(meses_df, m, idx),
                               'deuda_trx': dt.deuda_trx(meses_df, m, idx)}))
t = pd.concat(filas)
print('TP', int(t.y.sum()), 'FP', int((1 - t.y).sum()))
for c in ['prob', 'deuda', 'ctrx_quarter', 'prop_deuda', 'deuda_trx']:
    x = t[c].to_numpy('float64'); x = np.where(np.isnan(x), np.nanmin(x) - 1, x)
    a = roc_auc_score(t.y, x)
    por_mes = [roc_auc_score(g.y, np.nan_to_num(g[c].to_numpy('float64'), nan=-1e12)) for _, g in t.groupby('mes')]
    print(f'{c:14s} AUC TP vs FP {max(a, 1 - a):.3f}  por mes ' + ' '.join(f'{max(v, 1 - v):.3f}' for v in por_mes)
          + f'  mediana TP {t.loc[t.y == 1, c].median():.1f}  FP {t.loc[t.y == 0, c].median():.1f}')
