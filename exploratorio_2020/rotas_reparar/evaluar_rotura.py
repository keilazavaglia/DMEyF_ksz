"""Mide la rotura inducida (rotura_inducida.py) con la regla de plan_rotura.md.

Uso (desde py):  .venv/Scripts/python.exe exploratorio_2020/rotas_reparar/evaluar_rotura.py
Salida: resultados_rotura.csv y tabla por pantalla.
"""
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import evaluar_rotas as er                                     # medir(): AUC, meseta y corte fijo 3.900
import rotura_inducida as ri                                   # noqa: E402

MARGEN_MES = 2.4e6


def main():
    c = ri.clases_2019()
    clase = c[c.foto_mes == ri.MES][['numero_de_cliente', 'clase_ternaria']]
    med = {p.stem: er.medir(pd.read_csv(p), clase) for p in sorted(ri.SALIDA.glob('*.csv'))}
    limpio = med['limpio']
    filas = []
    for k in (1, 2, 3, 4):
        r = {v: med.get(f'k{k}_{v}') for v in ('roto', 'V0', 'R1')}
        if None in r.values():
            continue
        fila = {'k': k}
        for metrica in ('ganancia_3900', 'ganancia_meseta'):
            perdida = limpio[metrica] - r['roto'][metrica]
            fila[f'perdida_{metrica}'] = round(perdida / 1e6, 1)
            for v in ('V0', 'R1'):
                fila[f'{v}_vs_roto_{metrica}'] = round((r[v][metrica] - r['roto'][metrica]) / 1e6, 1)
                fila[f'recupera_{v}_{metrica}'] = (round((r[v][metrica] - r['roto'][metrica]) / perdida, 2)
                                                   if perdida >= MARGEN_MES else None)
        for v in ('roto', 'V0', 'R1'):
            fila[f'auc_{v}'] = r[v]['auc']
        filas.append(fila)
    t = pd.DataFrame(filas)
    t.to_csv(AQUI / 'resultados_rotura.csv', index=False)
    pd.set_option('display.width', 250)
    print('limpio:', limpio)
    print(t.T.to_string())
    k4 = t[t.k == 4]
    if len(k4):
        k4 = k4.iloc[0]
        ok = (k4['recupera_R1_ganancia_3900'] is not None and k4['recupera_R1_ganancia_3900'] >= 0.5
              and k4['R1_vs_roto_ganancia_3900'] >= k4['V0_vs_roto_ganancia_3900'])
        print('\nRegla (k = 4): R1 sirve encadenado ->', ok)


if __name__ == '__main__':
    main()
