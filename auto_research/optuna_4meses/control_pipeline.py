"""Control del pipeline con el modelo 4m como principal (decisión de KSZ, 05/12/2026).

1. Arma un estado de prueba (C:/Users/keila/datos/ensayo_2020/prueba_4m) igual al del ensayo justo antes de
   que llegue 202004: historia hasta 202003, procesados 202001-03 y listas de 202001-03. El estado del ensayo
   ('pipeline') no se toca.
2. Corre el pipeline (ensayo_2020/correr_ensayo.py, principal 4m, 10 semillas) con la llegada de 202004:
   mide el tiempo del mes completo (lectura + clase + R1 + variables + principal + sombra).
3. Referencia: el mismo modelo 4m en 202004 con el código de investigación
   (exploratorio_2020/comparacion_jaqui/correr_r1.predecir con los hiperparámetros del modelo 4m).
   La probabilidad del principal tiene que coincidir (diferencia <= 1e-9). Si no, se informa (no se frena nada:
   puede ser una diferencia entre las dos implementaciones de R1, y se diagnostica aparte).
4. Ganancia a 3.900 y AUC de las dos en 202004 (con el oráculo), para ver que sean razonables.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/optuna_4meses/control_pipeline.py
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
PY = AQUI.parents[1]
DATOS = Path('C:/Users/keila/datos/ensayo_2020')
ORIGEN, PRUEBA = DATOS / 'pipeline', DATOS / 'prueba_4m'
MES = 202004


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def armar_estado():
    if PRUEBA.exists():
        shutil.rmtree(PRUEBA)
    for sub in ('historia', 'input', 'output', 'listas'):
        (PRUEBA / sub).mkdir(parents=True)
    for p in (ORIGEN / 'historia').glob('*.parquet'):
        if int(p.stem) < MES:
            shutil.copy(p, PRUEBA / 'historia' / p.name)
    for p in (ORIGEN / 'listas').glob('*.csv'):
        if int(p.stem.split('_')[-1]) < MES:
            shutil.copy(p, PRUEBA / 'listas' / p.name)
    previos = [x for x in (ORIGEN / 'procesados.txt').read_text().split() if int(x) < MES]
    (PRUEBA / 'procesados.txt').write_text(''.join(x + '\n' for x in previos))
    reporte = PY / 'ensayo_2020' / 'resultados' / 'reporte_prueba_4m.csv'
    if reporte.exists():
        reporte.unlink()


def main():
    armar_estado()
    t = time.perf_counter()
    r = subprocess.run([sys.executable, '-u', 'correr_ensayo.py', '--estado', 'prueba_4m', '--meses', str(MES),
                        '--semillas', '10', '--principal', '4m'], cwd=PY / 'ensayo_2020')
    seg_proceso = time.perf_counter() - t
    if r.returncode != 0:
        raise SystemExit(f'El pipeline falló (código {r.returncode}).')
    rep = pd.read_csv(PY / 'ensayo_2020' / 'resultados' / 'reporte_prueba_4m.csv')
    tiempos = rep[[c for c in rep.columns if c.startswith('seg_')]].iloc[0].to_dict()
    pipe = pd.read_csv(PRUEBA / 'output' / f'churn_{MES}.csv')

    cj = cargar('cj', PY / 'exploratorio_2020' / 'comparacion_jaqui' / 'correr_r1.py')
    hp4m = json.loads((AQUI / 'hiperparametros.json').read_text())
    hp = {k: hp4m[k] for k in ('num_leaves', 'learning_rate', 'min_data_in_leaf', 'feature_fraction',
                               'bagging_fraction')}
    rotas = cj.rep.detectar_rotas(max(cj.inf.MESES))
    pres = cj.clases_presencia()
    ref, _, t_ref = cj.predecir(MES, rotas, pres, hp=hp, arboles=int(hp4m['arboles']))
    ref.to_csv(Path('C:/Users/keila/datos/comparacion_jaqui') / f'modelo_4m_pred_{MES}.csv', index=False)

    x = pipe.merge(ref, on='numero_de_cliente')
    dif = float((x['probabilidad'] - x['prob']).abs().max())
    salida = {'mes': MES, 'segundos_proceso_completo': round(seg_proceso, 1), **tiempos,
              'clientes_pipeline': len(pipe), 'clientes_ref': len(ref), 'clientes_comunes': len(x),
              'dif_max_prob_pipeline_vs_investigacion': dif, 'reproduce': bool(len(x) == len(ref) and dif <= 1e-9),
              'pipeline': cj.medir_mes(MES, pipe.rename(columns={'probabilidad': 'prob'})[['numero_de_cliente', 'prob']]),
              'investigacion': cj.medir_mes(MES, ref)}
    (AQUI / 'control_pipeline.json').write_text(json.dumps(salida, indent=1, default=float), encoding='utf-8')
    print(json.dumps(salida, indent=1, default=float), flush=True)


if __name__ == '__main__':
    main()
