"""Fase 3 (al final, una sola vez): octubre, noviembre y diciembre 2019.

Ninguna hipótesis se mantuvo, así que el vigente final es la base y no hay nada que confirmar (regla de PROMPT.md).
Lo que se informa, sin decidir nada: cómo le va a la base en esos meses y si la estructura de sus errores
(TP, FP, FN cerca, FN lejos) es la misma que en el estudio. Agosto y septiembre se agregan como referencia.
"""
import pandas as pd

import comun as c

BASE = c.DATOS / 'base'


def main():
    c.utf8()
    cl = c.clases()
    filas = []
    for m in (201906, 201907) + c.MESES_DECIDEN + (c.MES_CONFIRMA,) + c.MESES_EXTRA:
        cm = cl[cl.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        p = c.pred(BASE, m)
        r = c.ev.evaluar(p, cm)
        d = cm.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
        d['puesto'] = range(1, len(d) + 1)
        b2, co = d.clase_ternaria == 'BAJA+2', d.clase_ternaria == 'CONTINUA'
        filas.append({'mes': m, 'clientes': len(d), 'baja2': int(b2.sum()), 'auc': r['auc'],
                      'meseta_M': round(r['ganancia_meseta'] / 1e6, 1), 'envios_meseta': r['envios'],
                      'TP': int((b2 & (d.puesto <= 4100)).sum()), 'FP': int((co & (d.puesto <= 4100)).sum()),
                      'BAJA1_lista': int(((d.clase_ternaria == 'BAJA+1') & (d.puesto <= 4100)).sum()),
                      'FN_cerca': int((b2 & (d.puesto > 4100) & (d.puesto <= 15000)).sum()),
                      'FN_lejos': int((b2 & (d.puesto > 15000)).sum())})
    t = pd.DataFrame(filas)
    t['pct_FN_lejos'] = (100 * t.FN_lejos / (t.FN_cerca + t.FN_lejos)).round(0)
    t['recall_lista'] = (t.TP / t.baja2).round(3)
    t.to_csv(c.AQUI / 'fase3_base_oct_dic.csv', index=False)
    print(t.to_string(index=False))


if __name__ == '__main__':
    main()
