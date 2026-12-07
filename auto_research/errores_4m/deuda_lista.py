"""¿Los de arriba de la lista tienen deuda? (pregunta de KSZ, 07/12/2026). Descriptivo.

Lista de 4.100 del modelo 4m en jul/ago/sep 2019 (predicciones guardadas del juez). Para cada cliente:
  en rojo  = mcuenta_corriente < 0 (descubierto usado)
  Visa     = Visa_msaldototal > 0      Master = Master_msaldototal > 0
  alguna   = cualquiera de las tres
Se muestra el % con cada deuda por grupo (TP, FP, BAJA+1) y por tramo de la lista (puestos 1-1.000, ...),
y como referencia los CONTINUA fuera de la lista. Variables con R1, como las ve el modelo.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('errores_4m', AQUI / 'correr.py')
er = importlib.util.module_from_spec(spec)
spec.loader.exec_module(er)
rc, rp, o4 = er.rc, er.rp, er.o4


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in er.MESES}
    rp.reparar(meses_df, rotas, 'R1')
    partes = []
    for m in er.MESES:
        p = o4.pred_de(rc.REFERENCIA)(m).set_index('numero_de_cliente')['prob']
        puesto = p.rank(ascending=False, method='first')
        cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(p.index)
        d = meses_df[m].reindex(p.index)
        t = pd.DataFrame({'puesto': puesto, 'clase': cl,
                          'en_rojo': d['mcuenta_corriente'] < 0,
                          'visa': d['Visa_msaldototal'].fillna(0) > 0,
                          'master': d['Master_msaldototal'].fillna(0) > 0})
        t['alguna'] = t['en_rojo'] | t['visa'] | t['master']
        en_lista = t['puesto'] <= er.CORTE
        t['grupo'] = np.select([en_lista & (t.clase == 'BAJA+2'), en_lista & (t.clase == 'CONTINUA'),
                                en_lista & (t.clase == 'BAJA+1'), ~en_lista & (t.clase == 'BAJA+2'),
                                ~en_lista & (t.clase == 'CONTINUA')],
                               ['TP (baja atrapada)', 'FP (falsa alarma)', 'BAJA+1 en lista',
                                'FN (baja perdida)', 'CONTINUA fuera'], 'otro')
        t['tramo'] = pd.cut(t['puesto'], [0, 1000, 2000, 3000, 4100, np.inf],
                            labels=['1-1.000', '1.001-2.000', '2.001-3.000', '3.001-4.100', 'fuera'])
        partes.append(t)
    t = pd.concat(partes)
    cols = ['en_rojo', 'visa', 'master', 'alguna']
    pd.set_option('display.width', 200)
    g = t[t.grupo != 'otro'].groupby('grupo')
    print('% con deuda por grupo (3 meses juntos)')
    print((100 * g[cols].mean()).round(1).assign(clientes=g.size()).to_string())
    print('\n% con alguna deuda por tramo de la lista y grupo')
    tab = t[t.grupo.isin(['TP (baja atrapada)', 'FP (falsa alarma)', 'BAJA+1 en lista'])] \
        .pivot_table(index='tramo', columns='grupo', values='alguna', aggfunc='mean', observed=True)
    print((100 * tab).round(1).to_string())
    print('\nComposición de cada tramo (% de BAJA+2) y % con alguna deuda en todo el tramo')
    tr = t.groupby('tramo', observed=True)
    print(pd.DataFrame({'pct_baja2': 100 * tr.apply(lambda s: (s.clase == 'BAJA+2').mean()),
                        'pct_alguna_deuda': 100 * tr['alguna'].mean(),
                        'pct_en_rojo': 100 * tr['en_rojo'].mean()}).round(1).to_string())


if __name__ == '__main__':
    main()
