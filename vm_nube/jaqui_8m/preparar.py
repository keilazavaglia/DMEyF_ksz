"""Paso 1 (corre en la PC): arma el train de 8 meses de la receta de Jaqui y lo guarda listo para la VM.

Idea: en la VM no hay ni el código del repo ni la historia del pipeline (rutas de Windows). En vez de llevar
todo, se arma acá el train exacto que usaría un mes del pipeline (las 602 variables del modelo 4m, con R1 y
peso 2 a BAJA+2) y se guarda como "Dataset binario" de LightGBM: los datos ya discretizados en 255 cajas,
como los ve LightGBM. En la VM solo se entrena (lo que más tarda) y se mide cuánto.

Ventana: 8 meses hasta m-2. Para 201910 serían 201901..201908 (el primer mes de 2019 con 8 meses detrás).
No se predice ni se mira 201910 (octubre se mira una sola vez, al final): solo se mide tiempo.

Uso (desde py):  .venv/Scripts/python.exe -u vm_nube/jaqui_8m/preparar.py
Salida: C:/Users/keila/datos/vm_nube_jaqui_8m/train_8m.zip (fuera de OneDrive y fuera del repo: son datos).
"""
import importlib.util
import json
import sys
import time
import zipfile
from pathlib import Path

import lightgbm as lgb

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1] / 'auto_research'   # solo se lee código de ahí, no se escribe nada
SALIDA = Path('C:/Users/keila/datos/vm_nube_jaqui_8m')
TRAIN = [201901 + i for i in range(8)]          # 201901..201908


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rc = cargar('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')   # misma lectura que jaqui_v6_4m


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    SALIDA.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    rotas = {m: v for m, v in rc.rp.detectar_rotas(201909).items() if v}   # igual que en jaqui_v6_4m
    clases = rc.ri.clases_2019()
    # 'referencia' = receta del modelo 4m sin agregados; meses=[] porque no se predice nada
    X, y, w, nombres, _ = rc.leer('referencia', TRAIN, [], clases, rotas)
    t_variables = time.perf_counter() - t0
    print(f'variables: {X.shape[0]:,} filas x {X.shape[1]} columnas en {t_variables:.0f} s', flush=True)

    t1 = time.perf_counter()
    ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=rc.o4.DSP, free_raw_data=True).construct()
    t_dataset = time.perf_counter() - t1
    binario = SALIDA / 'train_8m.bin'
    if binario.exists():
        binario.unlink()
    ds.save_binary(str(binario))
    print(f'dataset de LightGBM: {t_dataset:.0f} s, {binario.stat().st_size / 1e6:.0f} MB', flush=True)

    # comprimido para que la subida por el navegador sea más corta
    with zipfile.ZipFile(SALIDA / 'train_8m.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(binario, 'train_8m.bin')
    print(f'zip: {(SALIDA / "train_8m.zip").stat().st_size / 1e6:.0f} MB', flush=True)

    info = {'train': TRAIN, 'filas': int(X.shape[0]), 'variables': int(X.shape[1]),
            'positivos': int(y.sum()), 'segundos_variables_pc': round(t_variables, 1),
            'segundos_dataset_pc': round(t_dataset, 1)}
    (AQUI / 'preparar_info.json').write_text(json.dumps(info, indent=1), encoding='utf-8')
    print(info, flush=True)


if __name__ == '__main__':
    main()
