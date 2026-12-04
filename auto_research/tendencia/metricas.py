"""Métricas informativas (no cambian la regla) de tendencia contra el vigente, por mes:
cantidad de BAJA+2, ganancia máxima posible (lista perfecta), ganancia meseta y con corte 3.900 en M y como %
de la máxima, AUC, precisión y recall de BAJA+2 en la lista de 3.900, y el peor mes.
Solo lee predicciones guardadas (segundos). Uso (desde py): .venv/Scripts/python.exe auto_research/tendencia/metricas.py
"""
import importlib.util
import json
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('tend', AQUI / 'correr.py')
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
TS, ev = T.TS, T.TS.ev


def metricas(p, c):
    d = c.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    es = (d['clase_ternaria'] == 'BAJA+2').to_numpy()
    n_b2 = int(es.sum())
    maxima = n_b2 * 1_072_500
    lista = es[:TS.CORTE]
    gan_3900 = TS.gan_corte(p, c)
    e = ev.evaluar(p, c)
    return {'BAJA+2': n_b2, 'max_M': maxima / 1e6,
            'meseta_M': e['ganancia_meseta'] / 1e6, 'meseta_%max': 100 * e['ganancia_meseta'] / maxima,
            '3900_M': gan_3900 / 1e6, '3900_%max': 100 * gan_3900 / maxima, 'auc': e['auc'],
            'precision_3900_%': 100 * lista.mean(), 'recall_3900_%': 100 * lista.sum() / n_b2}


def main():
    clases = T.ri.clases_2019()
    tabla = {}
    for m in TS.MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        tabla[m] = {'vigente': metricas(TS.pred('vigente', m), c), 'tendencia': metricas(T.pred(m), c)}
    peor = {k: min(TS.MESES, key=lambda m: tabla[m][k]['meseta_%max']) for k in ('vigente', 'tendencia')}
    tabla['peor_mes_meseta_%max'] = {k: [m, round(tabla[m][k]['meseta_%max'], 2)] for k, m in peor.items()}
    (AQUI / 'metricas.json').write_text(json.dumps(tabla, indent=1, default=float), encoding='utf-8')
    for m in TS.MESES:
        for k in ('vigente', 'tendencia'):
            print(m, f'{k:9s}', {a: round(b, 4) if isinstance(b, float) else b for a, b in tabla[m][k].items()})
    print('peor mes (meseta % de la máxima):', tabla['peor_mes_meseta_%max'])


if __name__ == '__main__':
    main()
