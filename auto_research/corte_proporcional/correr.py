"""Corte proporcional a las bajas esperadas contra el corte fijo 3.900 (plan.md de esta carpeta).

  corte_m = 3.900 x S(m) / S_train,  S = suma de probabilidades del 73 + R1 en el mes
  (S_train = promedio de S en los meses de train del mismo modelo, que es lo que el pipeline tiene al predecir)

2019 (juez): el 73 + R1 se reentrena igual que en la tanda de seis (mismas 10 semillas, mismas ventanas) solo
para tener las probabilidades de los meses de train. CONTROL: las de jul / ago / sep tienen que coincidir con las
guardadas en datos/tanda_seis/vigente (diferencia <= 1e-6); si no, se frena.
2020 (solo mirar, no decide): no hay modelos guardados, así que la referencia es la de un pipeline real que solo
tiene lo que ya predijo: S_ref = promedio de S de los 3 meses anteriores (listas del ensayo 2020, principal).

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/corte_proporcional/correr.py
"""
import importlib.util
import json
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


TS = cargar('tanda_seis', RAIZ / 'tanda_seis' / 'correr.py')
rp, ri, ev = TS.rp, TS.ri, TS.ev
SALIDA = Path('C:/Users/keila/datos/corte_proporcional')
BASE = 3900
ENSAYO = Path('C:/Users/keila/datos/ensayo_2020')


def s_train_2019(ventana, clases, rotas):
    """Promedio de la suma de probabilidades en los meses de train (10 semillas) + control contra lo guardado."""
    ruta = SALIDA / f'strain_{ventana}.json'
    if ruta.exists():
        return json.loads(ruta.read_text())
    train, meses = TS.VENTANAS[ventana]
    X, y, w, nombres, X_m = TS.leer_ventana('vigente', train, meses, clases, rotas)
    ds = rp.lgb.Dataset(X, label=y, weight=w, feature_name=nombres, free_raw_data=False,
                        params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1}).construct()
    p_tr = np.zeros(len(X))
    p_m = {m: np.zeros(len(Xp)) for m, (ids, Xp) in X_m.items()}
    for s in TS.SEMILLAS:
        mo = rp.lgb.train(rp.mod.parametros_lgb(rp.HP, s), ds, num_boost_round=rp.ARBOLES)
        p_tr += mo.predict(X) / len(TS.SEMILLAS)
        for m, (ids, Xp) in X_m.items():
            p_m[m] += mo.predict(Xp) / len(TS.SEMILLAS)
    for m, (ids, Xp) in X_m.items():                  # control: tiene que ser el vigente guardado
        g = TS.pred('vigente', m)
        dif = float(np.abs(g['prob'].to_numpy() - p_m[m]).max())
        print(f'control {m}: diferencia máxima {dif:.1e}', flush=True)
        if dif > 1e-6:
            raise SystemExit('No reproduce el vigente guardado: se frena.')
    n_por_mes = len(X) / len(train)
    res = {'S_train_por_mes': float(p_tr.sum() / len(train)), 'clientes_por_mes_train': n_por_mes}
    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(res, indent=1))
    return res


def evaluar_lista(p, c, n):
    d = c.merge(p, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    es = (d['clase_ternaria'] == 'BAJA+2').to_numpy()
    top = es[:n]
    g = float(np.where(top, 1_072_500, -27_500).sum())
    return {'envios': int(n), 'gan_M': g / 1e6, '%max': 100 * g / (es.sum() * 1_072_500),
            'precision_%': 100 * top.mean(), 'recall_%': 100 * top.sum() / es.sum(), 'BAJA+2': int(es.sum())}


def main():
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = ri.clases_2019()
    filas = []
    for ventana in TS.VENTANAS:
        st = s_train_2019(ventana, clases, rotas)
        for m in TS.VENTANAS[ventana][1]:
            p = TS.pred('vigente', m)
            c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
            ratio = p['prob'].sum() / st['S_train_por_mes']
            n = int(round(BASE * ratio))
            fijo, prop = evaluar_lista(p, c, BASE), evaluar_lista(p, c, n)
            filas.append({'mes': m, 'S_mes': p['prob'].sum(), 'S_train': st['S_train_por_mes'], 'ratio': ratio,
                          'corte_prop': n, 'BAJA+2': fijo['BAJA+2'], 'gan_fijo_M': fijo['gan_M'],
                          'gan_prop_M': prop['gan_M'], 'delta_M': prop['gan_M'] - fijo['gan_M'],
                          '%max_fijo': fijo['%max'], '%max_prop': prop['%max'],
                          'prec_fijo': fijo['precision_%'], 'prec_prop': prop['precision_%'],
                          'recall_fijo': fijo['recall_%'], 'recall_prop': prop['recall_%']})
    t = pd.DataFrame(filas)
    d = t['delta_M'].to_numpy()
    media = float(d.mean())
    if (d > 0).all() and media >= TS.MARGEN / 1e6:
        resultado = 'mantenido'
    elif abs(media) < TS.MARGEN / 1e6:
        resultado = 'empate'
    else:
        resultado = 'descartado'
    t.to_csv(AQUI / 'resultados_2019.csv', index=False)

    # ---- 2020: solo mirar. Referencia = promedio de S de los 3 meses anteriores (principal del ensayo).
    S = {m: pd.read_csv(ENSAYO / 'pipeline' / 'output' / f'churn_{m}.csv')['probabilidad'].sum()
         for m in range(202001, 202010)}
    filas20 = []
    for m in range(202004, 202010):
        p = pd.read_csv(ENSAYO / 'pipeline' / 'output' / f'churn_{m}.csv').rename(columns={'probabilidad': 'prob'})
        c = pd.read_parquet(ENSAYO / 'oraculo' / f'clase_{m}.parquet')[['numero_de_cliente', 'clase_ternaria']]
        ref = np.mean([S[rp.mes_mas(m, -k)] for k in (1, 2, 3)])
        n = int(round(BASE * S[m] / ref))
        fijo, prop = evaluar_lista(p, c, BASE), evaluar_lista(p, c, n)
        filas20.append({'mes': m, 'ratio': S[m] / ref, 'corte_prop': n, 'BAJA+2': fijo['BAJA+2'],
                        'gan_fijo_M': fijo['gan_M'], 'gan_prop_M': prop['gan_M'],
                        'delta_M': prop['gan_M'] - fijo['gan_M'], '%max_fijo': fijo['%max'], '%max_prop': prop['%max']})
    t20 = pd.DataFrame(filas20)
    t20.to_csv(AQUI / 'resultados_2020_exploratorio.csv', index=False)
    res = {'2019_delta_media_M': round(media, 2), '2019_resultado': resultado,
           '2019_peor_mes_%max': {'fijo': round(t['%max_fijo'].min(), 2), 'prop': round(t['%max_prop'].min(), 2)},
           '2020_delta_media_M (no decide)': round(float(t20['delta_M'].mean()), 2),
           '2020_meses_que_gana (no decide)': int((t20['delta_M'] > 0).sum())}
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding='utf-8')
    print(t.round(3).to_string(index=False))
    print(t20.round(3).to_string(index=False))
    print(json.dumps(res, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
