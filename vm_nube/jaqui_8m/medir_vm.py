"""Paso 2 (corre en la VM, y si se quiere también en la PC): cuánto tarda entrenar la receta de Jaqui con 8 meses.

Lee el train ya armado (train_8m.bin, de preparar.py) y entrena 10 semillas (100..109), una por una,
anotando el tiempo de cada una. No usa nada del repo: solo lightgbm.
Así, de una sola corrida sale cuántas semillas entran en los 15 minutos por mes.

Uso en la VM (en la carpeta donde está train_8m.bin):   python3 -u medir_vm.py
Uso en la PC (desde py):  .venv/Scripts/python.exe -u vm_nube/jaqui_8m/medir_vm.py C:/Users/keila/datos/vm_nube_jaqui_8m
"""
import csv
import os
import platform
import sys
import time
from pathlib import Path

import lightgbm as lgb

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('.')
SEMILLAS = list(range(100, 110))

# Hiperparámetros de Jaqui (intento 54), los mismos de jaqui_v6_4m/correr.py
HP_JAQUI = {'num_leaves': 252, 'learning_rate': 0.01463454808006292, 'min_data_in_leaf': 42,
            'feature_fraction': 0.6489050356246199, 'bagging_fraction': 0.8642280090307868}
ARBOLES = 1054
R_UNDERSAMPLING = 0.1


def parametros(semilla):
    """Copia de parametros_lgb de la iteración 73 (undersampling por bagging, r = 0,1)."""
    b = HP_JAQUI['bagging_fraction']
    return {'objective': 'binary', 'metric': 'auc', 'verbosity': -1, 'seed': semilla,
            'deterministic': True, 'force_col_wise': True,
            'num_leaves': HP_JAQUI['num_leaves'], 'learning_rate': HP_JAQUI['learning_rate'],
            'min_data_in_leaf': HP_JAQUI['min_data_in_leaf'], 'feature_fraction': HP_JAQUI['feature_fraction'],
            'bagging_freq': 1, 'pos_bagging_fraction': b, 'neg_bagging_fraction': b * R_UNDERSAMPLING}


def main():
    print(f'máquina: {platform.node()} | núcleos lógicos: {os.cpu_count()} | lightgbm {lgb.__version__}', flush=True)
    t0 = time.perf_counter()
    ds = lgb.Dataset(str(CARPETA / 'train_8m.bin'),
                     params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}).construct()
    t_carga = time.perf_counter() - t0
    print(f'carga del train: {t_carga:.0f} s | {ds.num_data():,} filas x {ds.num_feature()} variables', flush=True)

    filas = []
    acumulado = t_carga
    for i, s in enumerate(SEMILLAS, 1):
        t = time.perf_counter()
        lgb.train(parametros(s), ds, num_boost_round=ARBOLES)
        seg = time.perf_counter() - t
        acumulado += seg
        filas.append({'semilla': s, 'segundos': round(seg, 1), 'acumulado_min': round(acumulado / 60, 2)})
        print(f'semilla {s}: {seg:.0f} s | {i} semillas: {acumulado / 60:.1f} min acumulados', flush=True)

    with open(CARPETA / f'tiempos_{platform.node()}.csv', 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=['semilla', 'segundos', 'acumulado_min'])
        wr.writeheader()
        wr.writerows(filas)
    media = sum(x['segundos'] for x in filas) / len(filas)
    print(f'LISTO | media por semilla {media:.0f} s | 10 semillas {acumulado / 60:.1f} min (sin armar variables)',
          flush=True)


if __name__ == '__main__':
    main()
