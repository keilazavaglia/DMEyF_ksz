"""Modelo 4m + saldo y consumo de tarjeta sobre el límite (plan en plan.md, fijado antes de correr).

Para Visa y Master: saldo ÷ límite (Visa_msaldototal / Visa_mlimitecompra) y consumo ÷ límite
(Visa_mconsumototal / Visa_mlimitecompra). Vacío si no tiene límite (0 o vacío). Ej.: límite 100.000 y saldo
40.000 -> 0,4. Cada cociente con lag 1 y 2 y diferencias 1 y 2 (es una proporción: diferencia simple). 20 columnas.
Reutiliza rechequeo_4m/correr.py (R1, 602 variables, entrenamiento, control, juez).
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/limite_4m/correr.py
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('rechequeo_4m', AQUI.parent / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

SALIDA = Path('C:/Users/keila/datos/limite_4m')
VARIANTE = 'limite'
COCIENTES = {f'{t.lower()}_{n}_limite': (f'{t}_{m}', f'{t}_mlimitecompra')
             for t in ('Visa', 'Master') for n, m in (('saldo', 'msaldototal'), ('consumo', 'mconsumototal'))}
extra_original = rc.extra


def cocientes(meses_df, x, index):
    if x not in meses_df:
        return pd.DataFrame(np.nan, index=index, columns=list(COCIENTES), dtype='float32')
    d = meses_df[x]
    cols = {}
    for nombre, (num, lim) in COCIENTES.items():
        l = d[lim].astype('float64')
        cols[nombre] = (d[num].astype('float64') / l.where(l > 0)).astype('float32')
    return pd.DataFrame(cols).reindex(index)


def extra(variante, meses_df, x, index):
    if variante != VARIANTE:
        return extra_original(variante, meses_df, x, index)
    act = cocientes(meses_df, x, index)
    partes = [act]
    for k in (1, 2):
        ant = cocientes(meses_df, rc.rp.mes_mas(x, -k), index)
        partes += [ant.add_suffix(f'_lag{k}'), (act - ant).add_suffix(f'_dif{k}')]
    return pd.concat(partes, axis=1)


rc.extra = extra


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rc.rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    rc.SALIDA = SALIDA
    rc.control(clases, rotas)
    rc.entrenar(VARIANTE, clases, rotas, SALIDA / VARIANTE)
    f = rc.o4.informe(f'modelo 4m + {VARIANTE}', SALIDA / VARIANTE, rc.REFERENCIA, clases)
    (AQUI / 'resultado.json').write_text(json.dumps({VARIANTE: f}, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in rc.ts.MESES)
    print(f'{VARIANTE}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
          f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f} | '
          f'top5k {f["delta_top5k_media"]:+.1f}', flush=True)


if __name__ == '__main__':
    main()
