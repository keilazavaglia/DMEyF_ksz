"""Modelo 4m + proporción de deuda sobre (plata + deuda). Plan y regla en plan.md, fijados antes de correr.

Idea de KSZ ("saldo sobre deuda"), escrita como proporción acotada para no dividir por 0:
  plata = mcaja_ahorro + mcaja_ahorro_dolares + max(mcuenta_corriente, 0)
  deuda = max(-mcuenta_corriente, 0) + Visa_msaldototal + Master_msaldototal (tarjetas: vacío o negativo = 0)
  prop_deuda = deuda / (plata + deuda), entre 0 (solo plata) y 1 (solo deuda); vacío si las dos son 0.
Agrega prop_deuda, su lag 1 y 2 y sus deltas 1 y 2 ABSOLUTOS (ya es una proporción): 5 columnas.
Reutiliza todo de rechequeo_4m/correr.py; solo cambia la función que agrega columnas.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/saldo_deuda_4m/correr.py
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

VARIANTE = 'saldo_deuda'
SALIDA = Path('C:/Users/keila/datos/saldo_deuda_4m')
extra_original = rc.extra


def prop_deuda(meses_df, x, index):
    """deuda / (plata + deuda) del mes x; vacío si el cliente no estaba o si no tiene ni plata ni deuda."""
    if x not in meses_df:
        return pd.Series(np.nan, index=index, dtype='float32')
    d = meses_df[x]
    cc = d['mcuenta_corriente'].astype('float64')
    pos = lambda c: d[c].astype('float64').fillna(0).clip(lower=0)
    plata = pos('mcaja_ahorro') + pos('mcaja_ahorro_dolares') + cc.clip(lower=0)
    deuda = (-cc).clip(lower=0) + pos('Visa_msaldototal') + pos('Master_msaldototal')
    total = plata + deuda
    return (deuda / total.where(total > 0)).reindex(index).astype('float32')


def extra(variante, meses_df, x, index):
    if variante != VARIANTE:
        return extra_original(variante, meses_df, x, index)
    act = prop_deuda(meses_df, x, index)
    cols = {'prop_deuda': act}
    for k in (1, 2):
        ant = prop_deuda(meses_df, rc.rp.mes_mas(x, -k), index)
        cols[f'prop_deuda_lag{k}'] = ant
        cols[f'prop_deuda_delta{k}'] = (act - ant).astype('float32')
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
