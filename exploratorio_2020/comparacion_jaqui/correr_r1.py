"""73 + R1 (nominal) en 202001-202004 y medición de tiempo con ventana de 10 meses (EXPLORATORIO 2020).

Receta sin cambios: la de exploratorio_2020/inflacion/correr.py, variante "nominal" (= rotas_reparar R1):
modelo 73, hiperparámetros de la 7, 400 árboles, R1 antes de lags/deltas, ventana m-5..m-2,
10 semillas (100-109), rotas detectadas con rep.detectar_rotas(202009) (el detector es causal: cada mes
decide solo con sus meses anteriores).

Único agregado necesario: la clase de entrenamiento. El oráculo empieza en 201911, y para predecir 202001
se entrena con 201908-201911 (y la ventana de 10 meses usa desde 201905). Para los meses que no están en el
oráculo se calcula la clase por presencia en la historia, igual que hace el pipeline del ensayo
(prep.calcular_clase). Se verifica antes que la presencia coincide con el oráculo en 201911-202007.

Ejemplo de la ventana: para m = 202001, train = 201908, 201909, 201910, 201911 (m-5..m-2).

Uso (desde py; de a uno, nada en paralelo):
  .venv/Scripts/python.exe -u exploratorio_2020/comparacion_jaqui/correr_r1.py r1 202004 202001 202002 202003
      202004 es el control: tiene que reproducir inflacion_2020/nominal/pred_202004.csv (dif <= 1e-9).
      Cada mes ~9-10 min. Predicciones en C:/Users/keila/datos/comparacion_jaqui/.
  .venv/Scripts/python.exe -u exploratorio_2020/comparacion_jaqui/correr_r1.py tiempo 4
  .venv/Scripts/python.exe -u exploratorio_2020/comparacion_jaqui/correr_r1.py tiempo 10
      Una semilla (100) en 202004; mide armado, entrenamiento y RAM máxima. Cada uno en su propio proceso
      para que la RAM máxima sea solo de esa ventana. Agrega una fila a tiempos_10_meses.csv.
  .venv/Scripts/python.exe exploratorio_2020/comparacion_jaqui/correr_r1.py evaluar
      Tabla resultados_r1.csv: ganancia con 3.900 envíos, máximo en la grilla de 0,1 %, AUC, segundos.
  .venv/Scripts/python.exe -u exploratorio_2020/comparacion_jaqui/correr_r1.py grandes 4     (tarea 3a)
  .venv/Scripts/python.exe -u exploratorio_2020/comparacion_jaqui/correr_r1.py grandes 10    (tarea 3b)
      Misma receta 73 + R1, solo cambian los hiperparámetros por los del intento 54 de Jaqui (HP_JAQUI).
  .venv/Scripts/python.exe exploratorio_2020/comparacion_jaqui/correr_r1.py evaluar_2x2
      Tabla resultados_2x2.csv contra la referencia 73 + R1 de 4 meses, con la regla fijada antes.
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import psutil

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('inf', AQUI.parent / 'inflacion' / 'correr.py')
inf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inf)            # trae la receta: inf.rep (R1, historia, oráculo) e inf.mod (el 73)
rep, mod = inf.rep, inf.mod
spec = importlib.util.spec_from_file_location('prep', AQUI.parents[1] / 'auto_research' / 'preparar_datos.py')
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)           # calcular_clase (por presencia), la misma que usa el ensayo

SALIDA = Path('C:/Users/keila/datos/comparacion_jaqui')            # predicciones (fuera de OneDrive)
NOMINAL = Path('C:/Users/keila/datos/inflacion_2020/nominal')       # 73 + R1 nominal ya guardado
CONTROL = 202004
GAN, COSTO, CORTE = 1_072_500, 27_500, 3900

# Hiperparámetros del intento 54 de Jaqui (su S1, el que generó sus números de 2020). Fuente: su repo
# JaquelineGirabel/dmeyf2026_original, rama feature/pipeline, pipeline_c2/strategies/s1_us10/params.json.
# Se usan con nuestra misma función parametros_lgb (pos_bagging = bagging, neg_bagging = bagging × 0,1),
# que es la misma forma de undersampling que la suya (r = 0,1).
HP_JAQUI = {'num_leaves': 252, 'learning_rate': 0.01463454808006292, 'min_data_in_leaf': 42,
            'feature_fraction': 0.6489050356246199, 'bagging_fraction': 0.8642280090307868}
ARBOLES_JAQUI = 1054
MESES_2020 = [202001, 202002, 202003, 202004]


def clases_presencia():
    """{mes: Serie clase_ternaria} por presencia en la historia (meses con m+1 y m+2 disponibles)."""
    meses = sorted(int(p.stem) for p in rep.HISTORIA.glob('*.parquet'))
    pres = pd.concat([pd.read_parquet(rep.HISTORIA / f'{m}.parquet', columns=['numero_de_cliente', 'foto_mes'])
                      for m in meses])
    pres['clase_ternaria'] = prep.calcular_clase(pres)
    pres = pres.dropna(subset=['clase_ternaria'])
    return {m: g.set_index('numero_de_cliente')['clase_ternaria'] for m, g in pres.groupby('foto_mes')}


def verificar_presencia(pres):
    """La clase por presencia tiene que ser idéntica al oráculo donde los dos existen."""
    for m in sorted(pres):
        ruta = rep.ORACULO / f'clase_{m}.parquet'
        if not ruta.exists():
            continue
        o = pd.read_parquet(ruta).set_index('numero_de_cliente')['clase_ternaria']
        p = pres[m].reindex(o.index)
        if len(o) != len(pres[m]) or not (p == o).all():
            raise SystemExit(f'{m}: la clase por presencia no coincide con el oráculo; se frena.')
    print('Clase por presencia = oráculo en los meses comunes', flush=True)


def clase_de(x, pres):
    ruta = rep.ORACULO / f'clase_{x}.parquet'
    if ruta.exists():
        return pd.read_parquet(ruta).set_index('numero_de_cliente')['clase_ternaria']
    return pres[x]


def predecir(m, rotas, pres, ventana=rep.VENTANA, semillas=rep.SEMILLAS, hp=None, arboles=None):
    """inflacion/correr.predecir('nominal', ...) con ventana, semillas e hiperparámetros como parámetro y
    tiempos separados. hp/arboles None = los del 73 (rep.HP, rep.ARBOLES)."""
    hp = rep.HP if hp is None else hp
    arboles = rep.ARBOLES if arboles is None else arboles
    t0 = time.perf_counter()
    train = [rep.mes_mas(m, -k) for k in range(ventana + 1, 1, -1)]                # m-(v+1) .. m-2
    # Meses que no existen (201812 para lags de 201901/02 con ventana larga) quedan fuera: lag/delta vacíos,
    # igual que en tanda_seis.leer_ventana. Con ventana de 4 meses en 2020 están todos y no cambia nada.
    necesarios = sorted(x for x in {rep.mes_mas(x, -k) for x in train + [m] for k in range(3)}
                        if (rep.HISTORIA / f'{x}.parquet').exists())
    meses_df = {x: pd.read_parquet(rep.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente')
                for x in necesarios}
    hecho = rep.reparar(meses_df, rotas, 'R1')
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = clase_de(x, pres)
        X = mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any(), f'{x}: clientes sin clase'
        X_tr.append(X)
        y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', mod.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    filas_train = len(X_tr)
    nombres = list(X_tr.columns)
    dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                         weight=np.concatenate(w_tr), feature_name=nombres,
                         params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                         free_raw_data=True).construct()
    del X_tr
    X_m_df = mod.armar_variables(meses_df, m)
    ids = X_m_df.index
    X_m = X_m_df[nombres].to_numpy(np.float32)
    seg_armado = time.perf_counter() - t0
    pred = np.zeros(len(X_m))
    seg_train = seg_pred = 0.0
    for s in semillas:
        t = time.perf_counter()
        modelo = lgb.train(mod.parametros_lgb(hp, s), dtrain, num_boost_round=arboles)
        seg_train += time.perf_counter() - t
        t = time.perf_counter()
        pred += modelo.predict(X_m) / len(semillas)
        seg_pred += time.perf_counter() - t
    tiempos = {'train': f'{train[0]}-{train[-1]}', 'filas_train': filas_train, 'variables': len(nombres),
               'seg_armado': round(seg_armado, 1), 'seg_entrenamiento': round(seg_train, 1),
               'seg_prediccion': round(seg_pred, 1)}
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': pred}), hecho, tiempos


def correr_r1(meses):
    rotas = rep.detectar_rotas(max(inf.MESES))          # igual que el nominal: hasta 202009 (causal)
    pres = clases_presencia()
    verificar_presencia(pres)
    ruta_t = SALIDA / 'tiempos_r1.json'
    tiempos = json.loads(ruta_t.read_text()) if ruta_t.exists() else {}
    for m in meses:
        ruta = SALIDA / f'pred_{m}.csv'
        if ruta.exists():
            print(f'{m}: ya estaba', flush=True)
            continue
        pred, hecho, t = predecir(m, rotas, pres)
        SALIDA.mkdir(parents=True, exist_ok=True)
        pred.to_csv(ruta, index=False)
        tiempos[str(m)] = t
        ruta_t.write_text(json.dumps(tiempos, indent=1))
        print(f'{m}: {t}, reparado {({k: len(v) for k, v in hecho.items()})}', flush=True)
        if m == CONTROL:
            guardado = pd.read_csv(NOMINAL / f'pred_{m}.csv')
            x = guardado.merge(pred, on='numero_de_cliente', suffixes=('_g', '_c'))
            dif = float((x['prob_g'] - x['prob_c']).abs().max())
            print(f'CONTROL {m}: diferencia máxima contra el nominal guardado = {dif:.2e}', flush=True)
            if len(x) != len(guardado) or len(x) != len(pred) or dif > 1e-9:
                raise SystemExit('El control no reproduce el nominal: se frena todo.')


def correr_grandes(ventana, meses):
    """Tarea 3: receta 73 + R1 idéntica, solo cambian los hiperparámetros (los de Jaqui) y la ventana."""
    rotas = rep.detectar_rotas(max(inf.MESES))
    pres = clases_presencia()
    verificar_presencia(pres)
    carpeta = SALIDA / f'jaqui_hp_v{ventana}'
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta_t = carpeta / 'tiempos.json'
    tiempos = json.loads(ruta_t.read_text()) if ruta_t.exists() else {}
    for m in meses:
        ruta = carpeta / f'pred_{m}.csv'
        if ruta.exists():
            print(f'grandes v{ventana} {m}: ya estaba', flush=True)
            continue
        pred, hecho, t = predecir(m, rotas, pres, ventana=ventana, hp=HP_JAQUI, arboles=ARBOLES_JAQUI)
        pred.to_csv(ruta, index=False)
        tiempos[str(m)] = t
        ruta_t.write_text(json.dumps(tiempos, indent=1))
        print(f'grandes v{ventana} {m}: {t}, reparado {({k: len(v) for k, v in hecho.items()})}', flush=True)


def medir_tiempo(ventana):
    rotas = rep.detectar_rotas(max(inf.MESES))
    pres = clases_presencia()
    proc = psutil.Process()
    _, _, t = predecir(CONTROL, rotas, pres, ventana=ventana, semillas=[100])
    fila = {'mes': CONTROL, 'ventana_meses': ventana, 'semillas': 1, **t,
            'ram_max_gb': round(proc.memory_info().peak_wset / 1024 ** 3, 2),
            'nucleos': psutil.cpu_count(), 'ram_total_gb': round(psutil.virtual_memory().total / 1024 ** 3, 1)}
    ruta = AQUI / 'tiempos_10_meses.csv'
    previo = pd.read_csv(ruta) if ruta.exists() else pd.DataFrame()
    previo = previo[previo['ventana_meses'] != ventana] if len(previo) else previo
    pd.concat([previo, pd.DataFrame([fila])]).sort_values('ventana_meses').to_csv(ruta, index=False)
    print(fila, flush=True)


def auc(y, p):
    """AUC por rangos (Mann-Whitney), con empates promediados."""
    r = pd.Series(p).rank().to_numpy()
    n1 = y.sum()
    n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def medir_mes(m, pred):
    """Ganancia a 3.900, máximo en la grilla de 0,1 % de clientes (0,1 %..20 %) y AUC de BAJA+2."""
    clase = pd.read_parquet(rep.ORACULO / f'clase_{m}.parquet')
    d = clase.merge(pred, on='numero_de_cliente', how='left')
    assert len(d) == len(clase) == len(pred) and not d['prob'].isna().any(), f'{m}: clientes no coinciden'
    d = d.sort_values('prob', ascending=False, kind='stable')
    es_b2 = (d['clase_ternaria'].to_numpy() == 'BAJA+2')
    acum = np.cumsum(np.where(es_b2, GAN, -COSTO))
    n = len(d)
    grilla = [max(1, round(n * k / 1000)) for k in range(1, 201)]            # 0,1 % .. 20 %
    gan_grilla = [int(acum[c - 1]) for c in grilla]
    i = int(np.argmax(gan_grilla))
    return {'mes': m, 'clientes': n, 'baja2': int(es_b2.sum()),
            'ganancia_3900': int(acum[CORTE - 1]),
            'ganancia_max_grilla': gan_grilla[i], 'pct_max': round((i + 1) / 10, 1),
            'envios_max': grilla[i], 'auc': round(auc(es_b2.astype(int), d['prob'].to_numpy()), 5)}


def evaluar_2x2():
    """Tabla resultados_2x2.csv: referencia 73 + R1 (4 meses) y las celdas con hiperparámetros de Jaqui.
    Regla fijada antes: una variante gana si la media por mes a 3.900 es >= +2,7 M y gana >= 3 de 4 meses;
    la combinación se confirma si gana la de 10 meses y no la de 4."""
    variantes = {'73_v4': (SALIDA, SALIDA / 'tiempos_r1.json')}
    for v in (4, 10):
        c = SALIDA / f'jaqui_hp_v{v}'
        if all((c / f'pred_{m}.csv').exists() for m in MESES_2020):
            variantes[f'jaqui_hp_v{v}'] = (c, c / 'tiempos.json')
    filas = []
    for nombre, (carpeta, ruta_t) in variantes.items():
        tiempos = json.loads(ruta_t.read_text())
        for m in MESES_2020:
            filas.append({'variante': nombre, **medir_mes(m, pd.read_csv(carpeta / f'pred_{m}.csv')),
                          'seg_entrenamiento': tiempos[str(m)]['seg_entrenamiento']})
    r = pd.DataFrame(filas)
    ref = r[r.variante == '73_v4'].set_index('mes')['ganancia_3900']
    r['dif_3900_vs_ref'] = r['ganancia_3900'] - r['mes'].map(ref)
    r.to_csv(AQUI / 'resultados_2x2.csv', index=False)
    pd.set_option('display.width', 220)
    print(r.to_string(index=False))
    gana = {}
    for nombre, g in r[r.variante != '73_v4'].groupby('variante'):
        media, n_gana = g['dif_3900_vs_ref'].mean() / 1e6, int((g['dif_3900_vs_ref'] > 0).sum())
        gana[nombre] = media >= 2.7 and n_gana >= 3
        print(f'{nombre}: media {media:+.1f} M por mes, gana {n_gana} de 4 -> {"GANA" if gana[nombre] else "no gana"}')
    if 'jaqui_hp_v10' in gana:
        print('Combinación (gana 10 y no 4):', 'CONFIRMADA' if gana['jaqui_hp_v10'] and not gana.get('jaqui_hp_v4')
              else 'no confirmada')


def evaluar():
    tiempos = json.loads((SALIDA / 'tiempos_r1.json').read_text())
    filas = []
    for m in MESES_2020:
        filas.append({**medir_mes(m, pd.read_csv(SALIDA / f'pred_{m}.csv')),
                      'seg_entrenamiento': tiempos[str(m)]['seg_entrenamiento'],
                      'seg_armado': tiempos[str(m)]['seg_armado']})
    r = pd.DataFrame(filas)
    r.to_csv(AQUI / 'resultados_r1.csv', index=False)
    pd.set_option('display.width', 200)
    print(r.to_string(index=False))


if __name__ == '__main__':
    accion = sys.argv[1]
    if accion == 'r1':
        correr_r1([int(x) for x in sys.argv[2:]])
    elif accion == 'tiempo':
        medir_tiempo(int(sys.argv[2]))
    elif accion == 'evaluar':
        evaluar()
    elif accion == 'grandes':
        correr_grandes(int(sys.argv[2]), [int(x) for x in sys.argv[3:]] or MESES_2020)
    elif accion == 'evaluar_2x2':
        evaluar_2x2()
