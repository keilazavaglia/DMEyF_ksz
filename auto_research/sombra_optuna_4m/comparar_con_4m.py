# Sombra 4m y sombra vieja contra el modelo 4m (jul/ago/sep 2019), solo con predicciones guardadas. Desde py.
import importlib.util, numpy as np, pandas as pd
from pathlib import Path
def cargar(n, r):
    s = importlib.util.spec_from_file_location(n, r); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
oc = cargar('oc', 'auto_research/optuna_4meses/correr.py')
ts, ev, ri = oc.ts, oc.ev, oc.ri
clases = ri.clases_2019()
D = Path('C:/Users/keila/datos')
car = {'sombra_4m': D/'sombra_optuna_4m/sombra_4m', 'modelo_4m': D/'optuna_4meses/modelo_4m', 'sombra_vieja': D/'tanda_seis/sombra'}
def gan(p, c, n):
    d = c.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    b = (d['clase_ternaria'].to_numpy()[:n] == 'BAJA+2').sum()
    return b*1072500 - (n-b)*27500
for m in ts.MESES:
    c = clases[clases.foto_mes == m][['numero_de_cliente','clase_ternaria']]
    res = {}
    for k, cp in car.items():
        ids, a = oc.leer_semillas(cp, m)
        p = pd.DataFrame({'numero_de_cliente': ids, 'prob': a.mean(0)})
        r = ev.evaluar(p, c)
        semi = [ev.evaluar(pd.DataFrame({'numero_de_cliente': ids, 'prob': a[i]}), c)['ganancia_meseta'] for i in range(len(a))]
        res[k] = (r['ganancia_meseta'], gan(p, c, 4100), r['auc'], np.array(semi), ids)
    assert (res['sombra_4m'][4] == res['modelo_4m'][4]).all()
    for k in ('sombra_4m', 'sombra_vieja'):
        d = res[k][3] - res['modelo_4m'][3]
        print(m, k, 'vs 4m: meseta %.2f M, a 4100 %.2f M, AUC %.4f vs %.4f, semillas: delta medio %.2f M, gana %d/10' % (
            (res[k][0]-res['modelo_4m'][0])/1e6, (res[k][1]-res['modelo_4m'][1])/1e6, res[k][2], res['modelo_4m'][2], d.mean()/1e6, (d > 0).sum()))
