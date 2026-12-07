"""Modelo 4m + delta 1 (solo orden 1) del resto de las variables. Plan y regla en plan.md, fijados antes de correr.

Pedido de KSZ (07/12): el 05/12 "deltas 1 y 2 de todas" empató (-1,57 M). Esta variante es el punto intermedio:
el modelo 4m tal cual (lags 1 y 2 de todo + deltas 1 y 2 relativos de los 73 montos, R1) MÁS el delta 1
absoluto (valor actual - lag 1) de las variables que no son montos (conteos, banderas, fechas).

Reutiliza todo de rechequeo_4m/correr.py (lectura, entrenamiento, control, juez); solo cambia la función que
agrega columnas. Referencia: el modelo 4m guardado (10 semillas 100-109), juez julio/agosto/septiembre 2019.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/delta1_4m/correr.py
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

VARIANTE = 'delta1_resto'
SALIDA = Path('C:/Users/keila/datos/delta1_4m')
extra_original = rc.extra


def extra(variante, meses_df, x, index):
    """Delta 1 absoluto (actual - mes anterior) de las variables que no son montos."""
    if variante != VARIANTE:
        return extra_original(variante, meses_df, x, index)
    cols = [c for c in meses_df[x].columns if c not in rc.mod.NO_VARIABLES]
    resto = [c for c in cols if c not in rc.montos(cols)]
    act = meses_df[x][resto].astype('float32')
    ant = rc.rp.mes_mas(x, -1)
    if ant in meses_df:
        a = meses_df[ant][resto].astype('float32').reindex(act.index)
    else:
        a = pd.DataFrame(np.nan, index=act.index, columns=resto, dtype='float32')
    return (act - a).add_suffix('_delta1').reindex(index)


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
