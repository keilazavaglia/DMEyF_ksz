"""Fase 0: predicciones de la BASE (modelo 4m + R1, ventana móvil) que usan las fases siguientes.

  1. Control: la base de 201908 (train 201903-06) tiene que reproducir el modelo 4m guardado del juez.
  2. Estudio: 201906 (train 201901-04) y 201907 (train 201902-05), 10 semillas.
  3. Rotación: ventana 201902-05, clientes partidos en 5 grupos por numero_de_cliente; cada grupo se predice
     en 201903, 201904 y 201905 con un modelo que no vio a esos clientes. 5 semillas (100-104).
  4. Decisión: 201909 (train 201904-07). 201908 ya está del paso 1.
  5. Ruido: la base de 201908 y 201909 con otras 10 semillas (200-209), solo para comparar con el margen.
  6. Confirmación y extra: 201910, 201911, 201912 (se guardan; NO se evalúan hasta el final).

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/errores_autoresearch/fase0_base.py
(retoma: lo guardado no se vuelve a entrenar)
"""
import time

import lightgbm as lgb
import numpy as np
import pandas as pd

import comun as c

BASE = c.DATOS / 'base'
ROT = c.DATOS / 'base_rotacion'
S200 = c.DATOS / 'base_s200'
GRUPOS = 5


def control():
    ids_c, a = c.o4.leer_semillas(BASE, 201908)
    ids_g, g = c.o4.leer_semillas(c.REF_GUARDADA, 201908)
    assert (ids_c == ids_g).all(), 'clientes distintos'
    dif = float(np.abs(a - g).max())
    print(f'CONTROL base 201908 contra el modelo 4m guardado (10 semillas): diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('La base no reproduce el modelo 4m guardado: se frena.')


def rotacion():
    if all((ROT / f'semillas_{m}.npy').exists() for m in c.MESES_ROTACION):
        return
    t = time.perf_counter()
    train = [201902, 201903, 201904, 201905]
    X, y, w, nombres, X_m = c.leer([], train, list(c.MESES_ROTACION))
    # ids de cada fila de train, en el mismo orden que X
    ms = c.leer_meses(train, 3)
    ids_tr = np.concatenate([c.mod.armar_variables(ms, x).index.to_numpy() for x in train])
    del ms
    assert len(ids_tr) == len(y)
    grupo_tr = ids_tr % GRUPOS
    semillas = list(range(100, 105))
    salida = {m: np.full((len(semillas), len(X_m[m][0])), np.nan) for m in X_m}
    for gr in range(GRUPOS):
        keep = grupo_tr != gr
        ds = lgb.Dataset(X[keep], label=y[keep], weight=w[keep], feature_name=nombres, params=c.o4.DSP,
                         free_raw_data=True).construct()
        for i, s in enumerate(semillas):
            mo = lgb.train(c.mod.parametros_lgb(c.HP, s), ds, num_boost_round=c.ARBOLES)
            for m, (ids, Xp) in X_m.items():
                sel = ids % GRUPOS == gr
                salida[m][i, sel] = mo.predict(Xp[sel].to_numpy(np.float32))
        del ds
        print(f'  rotación grupo {gr}: {time.perf_counter() - t:.0f} s', flush=True)
    ROT.mkdir(parents=True, exist_ok=True)
    for m, (ids, Xp) in X_m.items():
        assert not np.isnan(salida[m]).any()
        np.save(ROT / f'semillas_{m}.npy', salida[m])
        pd.Series(ids).to_csv(ROT / f'clientes_{m}.csv', index=False)


def ruido():
    cl = c.clases()
    filas = []
    for m in c.MESES_DECIDEN:
        cm = cl[cl.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        a = c.ev.evaluar(c.pred(BASE, m), cm)['ganancia_meseta']
        b = c.ev.evaluar(c.pred(S200, m), cm)['ganancia_meseta']
        filas.append(b - a)
        print(f'RUIDO {m}: base semillas 200-209 menos base 100-109 = {(b - a) / 1e6:+.2f} M', flush=True)
    print(f'RUIDO media de los 2 meses: {np.mean(filas) / 1e6:+.2f} M (margen fijado {c.MARGEN / 1e6:.2f} M)',
          flush=True)


def main():
    c.utf8()
    t0 = time.perf_counter()
    c.entrenar_mes([], 201908, BASE, importancia=True)
    control()
    for m in c.MESES_ESTUDIO:
        c.entrenar_mes([], m, BASE, importancia=True)
    rotacion()
    print('FASE 0 ESTUDIO LISTA', flush=True)
    c.entrenar_mes([], 201909, BASE, importancia=True)
    for m in c.MESES_DECIDEN:
        c.entrenar_mes([], m, S200, semillas=list(range(200, 210)))
    ruido()
    for m in (c.MES_CONFIRMA,) + c.MESES_EXTRA:
        c.entrenar_mes([], m, BASE)
    print(f'FASE 0 COMPLETA: {(time.perf_counter() - t0) / 60:.0f} min', flush=True)


if __name__ == '__main__':
    main()
