"""Resumen post-hoc del ensayo 2020 (después de la última vuelta; no cambia nada del modelo).

Para cada lista de cada estrategia (202001 a 202009) mide con el ORÁCULO:
  ganancia real, ganancia ideal del mes (todas las BAJA+2 acertadas, sin envíos de más),
  real / ideal, mejor corte posible de esa lista y real / mejor, AUC, precisión, recall, envíos.
202008 y 202009 no se pueden medir dentro de la secuencia (su clase se conoce en 202010-11): se marcan
como "fuera de secuencia". También suma la diferencia principal − sombra y los tiempos por vuelta.

Uso (desde py/ensayo_2020):  ../.venv/Scripts/python.exe analizar_ensayo.py
"""
import json
from pathlib import Path

import pandas as pd

import verificar

AQUI = Path(__file__).resolve().parent
DATOS = Path('C:/Users/keila/datos/ensayo_2020')
LISTAS = DATOS / 'pipeline' / 'listas'
MESES = [202000 + m for m in range(1, 10)]


def main():
    filas = []
    for mes in MESES:
        orac = pd.read_parquet(DATOS / 'oraculo' / f'clase_{mes}.parquet')
        for estr in ('principal', 'sombra'):
            r = verificar.medir(pd.read_csv(LISTAS / f'{estr}_{mes}.csv'), orac)
            r['ganancia_ideal'] = r['baja2_del_mes'] * verificar.GANANCIA_ACIERTO
            r['real_sobre_ideal'] = round(r['ganancia_real'] / r['ganancia_ideal'], 4)
            r.update({'mes': mes, 'estrategia': estr, 'en_secuencia': mes <= 202007})
            filas.append(r)
    t = pd.DataFrame(filas)
    t.to_csv(AQUI / 'resultados' / 'resumen_listas.csv', index=False)

    p = t[t.estrategia == 'principal'].set_index('mes')
    s = t[t.estrategia == 'sombra'].set_index('mes')
    dif = pd.DataFrame({
        'dif_ganancia': p['ganancia_real'] - s['ganancia_real'],
        'dif_puntos_ideal': ((p['real_sobre_ideal'] - s['real_sobre_ideal']) * 100).round(1),
        'dif_auc': (p['auc_baja2'] - s['auc_baja2']).round(4),
    })
    dif.to_csv(AQUI / 'resultados' / 'diferencia_principal_sombra.csv')

    controles = [json.loads(l) for l in open(AQUI / 'resultados' / 'controles_pipeline.jsonl', encoding='utf-8')]
    tiempos = pd.DataFrame([{'mes': c['mes'], 'minutos': round(c['segundos'] / 60, 1),
                             'formato_ok': not c['problemas_formato'],
                             'coincide_oraculo': all(v for k, v in c.items() if k.endswith('coincide_oraculo'))}
                            for c in controles])
    tiempos.to_csv(AQUI / 'resultados' / 'tiempos_y_controles.csv', index=False)

    pd.set_option('display.width', 250)
    cols = ['mes', 'estrategia', 'baja2_del_mes', 'envios', 'ganancia_real', 'real_sobre_ideal',
            'real_sobre_maxima', 'n_optimo', 'auc_baja2', 'precision_baja2', 'recall_baja2', 'en_secuencia']
    print(t[cols].to_string(index=False))
    print(dif.to_string())
    print(tiempos.to_string(index=False))


if __name__ == '__main__':
    main()
