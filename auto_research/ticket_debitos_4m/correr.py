"""Modelo 4m + ticket de débitos automáticos de la cuenta. Plan y regla en plan.md, fijados antes de correr.

Agrega 5 columnas al modelo 4m: ticket = mcuenta_debitos_automaticos / ccuenta_debitos_automaticos (vacío si la
cantidad es 0), su lag 1 y 2, y sus deltas relativos 1 y 2 (como los montos del 4m).
Reutiliza todo de rechequeo_4m/correr.py (lectura con R1, entrenamiento, control, juez); solo cambia la función
que agrega columnas. Referencia: el modelo 4m guardado (10 semillas 100-109), juez julio/agosto/septiembre 2019.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/ticket_debitos_4m/correr.py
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

VARIANTE = 'ticket_debitos'
SALIDA = Path('C:/Users/keila/datos/ticket_debitos_4m')
extra_original = rc.extra


def ticket(meses_df, x, index):
    """Monto por débito del mes x para los clientes de `index`; vacío si no tuvo débitos o no estaba ese mes."""
    if x not in meses_df:
        return pd.Series(np.nan, index=index, dtype='float32')
    d = meses_df[x]
    cant = d['ccuenta_debitos_automaticos'].astype('float64')
    t = d['mcuenta_debitos_automaticos'].astype('float64') / cant.where(cant > 0)
    return t.reindex(index).astype('float32')


def extra(variante, meses_df, x, index):
    if variante != VARIANTE:
        return extra_original(variante, meses_df, x, index)
    act = ticket(meses_df, x, index)
    cols = {'ticket_debitos': act}
    for k in (1, 2):
        ant = ticket(meses_df, rc.rp.mes_mas(x, -k), index)
        cols[f'ticket_debitos_lag{k}'] = ant
        base = ant.abs()
        cols[f'ticket_debitos_delta{k}'] = ((act - ant) / base.where(base > 0)).astype('float32')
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
