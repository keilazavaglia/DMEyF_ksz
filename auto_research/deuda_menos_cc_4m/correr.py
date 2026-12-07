"""Modelo 4m + deuda menos cuenta corriente. Plan y regla en plan.md, fijados antes de correr.

Idea de KSZ ("deuda menos cuenta corriente, y lags"):
  deuda_menos_cc = Visa_msaldototal + Master_msaldototal - mcuenta_corriente (con su signo)
  (tarjetas: vacío o negativo = 0). Si la cuenta corriente está en rojo, su rojo SUMA a la deuda; si está en
  positivo, esa plata se descuenta de lo que debe en las tarjetas. Alto = debe mucho y no tiene con qué.
Agrega deuda_menos_cc, su lag 1 y 2 y sus deltas relativos 1 y 2 (es un monto, como los del 4m): 5 columnas.
Reutiliza todo de rechequeo_4m/correr.py; solo cambia la función que agrega columnas.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/deuda_menos_cc_4m/correr.py
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent

spec = importlib.util.spec_from_file_location('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)          # trae o4, ts, rp, ri, mod, HP, ARBOLES y las funciones leer/entrenar/control

VARIANTE = 'deuda_menos_cc'
SALIDA = Path('C:/Users/keila/datos/deuda_menos_cc_4m')
extra_original = rc.extra


def deuda_menos_cc(meses_df, x, index):
    """Tarjetas - cuenta corriente (con signo) del mes x; vacío si el cliente no estaba ese mes."""
    if x not in meses_df:
        return pd.Series(np.nan, index=index, dtype='float32')
    d = meses_df[x]
    pos = lambda c: d[c].astype('float64').fillna(0).clip(lower=0)
    v = pos('Visa_msaldototal') + pos('Master_msaldototal') - d['mcuenta_corriente'].astype('float64').fillna(0)
    return v.reindex(index).astype('float32')


def extra(variante, meses_df, x, index):
    if variante != VARIANTE:
        return extra_original(variante, meses_df, x, index)
    act = deuda_menos_cc(meses_df, x, index)
    cols = {'deuda_menos_cc': act}
    for k in (1, 2):
        ant = deuda_menos_cc(meses_df, rc.rp.mes_mas(x, -k), index)
        cols[f'deuda_menos_cc_lag{k}'] = ant
        base = ant.abs()
        cols[f'deuda_menos_cc_delta{k}'] = ((act - ant) / base.where(base > 0)).astype('float32')
    return pd.DataFrame(cols, index=index)


rc.extra = extra                     # leer() busca `extra` en el módulo rechequeo_4m


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rc.rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    print('Hiperparámetros del modelo 4m:', rc.HP, 'árboles', rc.ARBOLES, flush=True)
    rc.SALIDA = SALIDA               # el control escribe en la carpeta de esta prueba
    rc.control(clases, rotas)
    rc.entrenar(VARIANTE, clases, rotas, SALIDA / VARIANTE)
    f = rc.o4.informe(f'modelo 4m + {VARIANTE}', SALIDA / VARIANTE, rc.REFERENCIA, clases)
    (AQUI / 'resultado.json').write_text(json.dumps({VARIANTE: f}, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in rc.ts.MESES)
    print(f'{VARIANTE}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
          f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f}',
          flush=True)


if __name__ == '__main__':
    main()
