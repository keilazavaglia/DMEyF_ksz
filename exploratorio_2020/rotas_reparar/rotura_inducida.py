"""Rotura inducida en 2019: ¿cuánto recupera R1 (mes anterior, encadenado) cuando una rotura dura k meses?

Se ponen en 0 dos variables importantes (las que eligió KSZ: mtarjeta_visa_consumo y mcuentas_saldo, que
además se rompieron de verdad en 202006) durante k = 1, 2, 3 y 4 meses seguidos que terminan en 201909, el
mes que se predice. Train 201904-07 (ventana de 4 meses), así que con k >= 3 la rotura también entra al train.

Por cada k: "roto" (sin reparar), V0 (vacío) y R1 (mes anterior encadenado, hasta 4 meses). Más un modelo
"limpio" sin rotura. Mismo modelo 73 que en reparar.py, con 5 semillas (100-104), como se juzga en 2019.
Las roturas reales de 2019 (201904, 201905) quedan como vienen en todas las variantes: solo se repara lo inducido.

Medida: recupera = (R1 - roto) / (limpio - roto), con la ganancia de corte fijo 3.900 y la meseta.
Regla (plan_rotura.md): R1 sirve encadenado si en k = 4 recupera >= 50 % de lo perdido y no queda peor que V0.

Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/rotas_reparar/rotura_inducida.py
"""
import importlib.util
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import reparar as rp                                           # noqa: E402

spec = importlib.util.spec_from_file_location('prep', rp.AUTO / 'preparar_datos.py')
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)

ROMPER = ['mtarjeta_visa_consumo', 'mcuentas_saldo']
MES = 201909
SEMILLAS = list(range(100, 105))
SALIDA = rp.SALIDA / 'inducida'


def clases_2019():
    """Clase por presencia (como el ensayo) con 201901-201911; solo se usan la presencia, no las variables."""
    pres = pd.concat([pd.read_parquet(rp.HISTORIA / f'{m}.parquet', columns=['numero_de_cliente', 'foto_mes'])
                      for m in [201901 + i for i in range(11)]])
    pres['clase_ternaria'] = prep.calcular_clase(pres)
    return pres.dropna(subset=['clase_ternaria'])


def correr(nombre, k, variante, rotas_reales, clases):
    ruta = SALIDA / f'{nombre}.csv'
    if ruta.exists():
        print(f'{nombre}: ya estaba', flush=True)
        return
    t = time.perf_counter()
    m = MES
    train = [rp.mes_mas(m, -j) for j in range(rp.VENTANA + 1, 1, -1)]
    necesarios = sorted({rp.mes_mas(x, -j) for x in train + [m] for j in range(3)})
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rotos = [rp.mes_mas(MES, -j) for j in range(k)]               # k meses seguidos terminando en 201909
    # Solo se reparan las roturas inducidas: las reales de 2019 quedan como vienen en todas las variantes,
    # así limpio, roto, V0 y R1 difieren únicamente en la rotura inducida y en cómo se trata.
    rotas = {}
    for x in rotos:
        for v in ROMPER:
            meses_df[x][v] = 0.0                                   # la rotura: todos en 0
        rotas[x] = rotas.get(x, []) + ROMPER                       # el detector las marcaría (0 exacto, nivel alto)
    if variante != 'roto':
        rp.reparar(meses_df, rotas, variante)
    X_tr, y_tr, w_tr = [], [], []
    for x in train:
        cl = clases[clases.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria']
        X = rp.mod.armar_variables(meses_df, x)
        cl = cl.reindex(X.index)
        assert not cl.isna().any()
        X_tr.append(X)
        y_tr.append(cl.isin(rp.mod.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', rp.mod.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    dtrain = rp.lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                            weight=np.concatenate(w_tr), feature_name=nombres,
                            params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                            free_raw_data=True).construct()
    del X_tr
    X_m_df = rp.mod.armar_variables(meses_df, m)
    X_m = X_m_df[nombres].to_numpy(np.float32)
    pred = np.zeros(len(X_m))
    for s in SEMILLAS:
        modelo = rp.lgb.train(rp.mod.parametros_lgb(rp.HP, s), dtrain, num_boost_round=rp.ARBOLES)
        pred += modelo.predict(X_m) / len(SEMILLAS)
    SALIDA.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({'numero_de_cliente': X_m_df.index, 'prob': pred}).to_csv(ruta, index=False)
    print(f'{nombre}: {time.perf_counter() - t:.0f} s, rotos {rotos}', flush=True)


def main():
    rotas_reales = {m: v for m, v in rp.detectar_rotas(MES).items() if v}
    print('Rotas reales hasta 201909:', {m: len(v) for m, v in rotas_reales.items()}, flush=True)
    clases = clases_2019()
    # limpio: sin rotura inducida; las rotas reales de 2019 quedan como vienen (igual que "roto")
    correr('limpio', 0, 'roto', rotas_reales, clases)
    for k in (1, 2, 3, 4):
        for variante in ('roto', 'V0', 'R1'):
            correr(f'k{k}_{variante}', k, variante, rotas_reales, clases)


if __name__ == '__main__':
    main()
