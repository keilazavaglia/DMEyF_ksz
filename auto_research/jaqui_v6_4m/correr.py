"""Receta con los hiperparámetros de Jaqui (intento 54) y ventana de 6 meses, contra el modelo 4m. Plan en plan.md.

Misma receta que el modelo 4m (602 variables, R1, peso 2 a BAJA+2, undersampling r = 0,1, semillas 100-109).
Cambian dos cosas a la vez, a propósito (es "la receta de Jaqui" como paquete, la que se llevaría a la VM):
  - hiperparámetros de Jaqui: 252 hojas, lr 0,0146, min_data 42, feature_fraction 0,649, bagging 0,864, 1.054 árboles
  - ventana de train de 6 meses hasta m-2 (julio: 5, el máximo posible, porque 201812 no existe)
Ejemplo: para agosto 2019 se entrena con 201901..201906 y se predice 201908.
Mide además el tiempo real de entrenar 10 semillas por ventana (la de 6 meses = lo que tardaría un mes del pipeline).
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/jaqui_v6_4m/correr.py
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rc = cargar('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')     # plantilla: leer, entrenar, control
o4, ts = rc.o4, rc.ts

SALIDA = Path('C:/Users/keila/datos/jaqui_v6_4m')
VARIANTE = 'jaqui_v6'
# Fuente: exploratorio_2020/comparacion_jaqui/correr_r1.py (HP_JAQUI, ARBOLES_JAQUI), del repo de Jaqui.
HP_JAQUI = {'num_leaves': 252, 'learning_rate': 0.01463454808006292, 'min_data_in_leaf': 42,
            'feature_fraction': 0.6489050356246199, 'bagging_fraction': 0.8642280090307868}
ARBOLES_JAQUI = 1054
CORTE = 4100


def ganancia_corte(prob, clase, n):
    """Ganancia de mandar estímulo a los n clientes de mayor probabilidad."""
    top = np.argsort(-prob, kind='stable')[:n]
    b2 = (clase[top] == 'BAJA+2').sum()
    return 1_072_500 * b2 - 27_500 * (n - b2)


def delta_4100(clases):
    """Δ de ganancia a 4.100 (corte del pipeline), por mes y semilla pareada. Informa, no decide."""
    out = {}
    for m in ts.MESES:
        ids_v, a_v = o4.leer_semillas(SALIDA / VARIANTE, m)
        ids_r, a_r = o4.leer_semillas(rc.REFERENCIA, m)
        assert (ids_v == ids_r).all(), f'{m}: clientes distintos'
        c = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(ids_r).to_numpy()
        d = [ganancia_corte(v, c, CORTE) - ganancia_corte(r, c, CORTE) for v, r in zip(a_v, a_r)]
        out[m] = {'media': float(np.mean(d)), 'desvio': float(np.std(d)), 'gana_semillas': int(sum(x > 0 for x in d))}
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rc.rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    # 1. control: la plantilla, con los hiperparámetros del 4m, reproduce el 4m guardado (semilla 100)
    rc.control(clases, rotas)
    # 2. la receta de Jaqui: se cambian los hiperparámetros que lee la plantilla y se usa su ventana de 6 meses
    rc.HP, rc.ARBOLES = HP_JAQUI, ARBOLES_JAQUI
    print('Hiperparámetros de Jaqui:', rc.HP, 'árboles', rc.ARBOLES, flush=True)
    tiempos = {}
    todas = dict(rc.VENTANAS6)
    for ventana, (train, meses) in todas.items():
        t = time.perf_counter()
        rc.VENTANAS6 = {ventana: (train, meses)}                 # una ventana por vez, para medir su tiempo
        rc.entrenar('ventana6', clases, rotas, SALIDA / VARIANTE)
        tiempos[ventana] = {'train': train, 'meses_train': len(train), 'minutos': round((time.perf_counter() - t) / 60, 1)}
        print(f'{ventana}: {tiempos[ventana]["minutos"]} min (armado de datos + 10 semillas)', flush=True)
    # 3. juez de siempre contra el 4m guardado
    f = o4.informe('receta Jaqui con 6 meses contra modelo 4m', SALIDA / VARIANTE, rc.REFERENCIA, clases)
    f['delta_4100'] = delta_4100(clases)
    f['tiempos'] = tiempos
    (AQUI / 'resultado.json').write_text(json.dumps(f, indent=1, ensure_ascii=False, default=float), encoding='utf-8')
    por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
    d41 = ', '.join(f'{f["delta_4100"][m]["media"] / 1e6:+.1f}' for m in ts.MESES)
    print(f'{VARIANTE}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
          f'Δ 4.100 ({d41}) | Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | '
          f'Δ AUC media {f["delta_auc_media"]:+.4f} | tiempos {tiempos}', flush=True)


if __name__ == '__main__':
    main()
