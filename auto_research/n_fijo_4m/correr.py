"""N fijo de envíos recalculado con el modelo principal 4m (plan y regla en plan.md, fijados antes de correr).

Idea: para cada mes del juez (julio, agosto y septiembre 2019) se ordena a los clientes de mayor a menor
probabilidad (promedio de las 10 semillas guardadas del 4m) y se arma la curva de ganancia acumulada:
ganancia(N) = lo que se gana estimulando a los primeros N. Se SUMAN las tres curvas y el N fijo es donde la
suma (suavizada igual que la "meseta" del juez, promedio móvil de 2.001 clientes) es máxima.

Ejemplo: si con N = 4.000 se gana 250 M en julio, 240 M en agosto y 256 M en septiembre, la suma en 4.000 es
746 M; se busca el N donde esa suma es la mayor.

No entrena nada: solo lee predicciones guardadas. Octubre 2019 no se mira.
2020 (enero a abril, lo único que existe del 4m) es un chequeo exploratorio aparte: no elige nada.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/n_fijo_4m/correr.py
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


ts = cargar('tanda_seis', RAIZ / 'tanda_seis' / 'correr.py')   # trae clases_2019 (ri) y evaluar (ev)
ri, ev = ts.ri, ts.ev

PRED_4M = Path('C:/Users/keila/datos/optuna_4meses/modelo_4m')  # 10 semillas del 4m, meses del juez
LISTAS_2020 = Path('C:/Users/keila/datos/ensayo_2020/prueba_4m/listas')
ORACULO_2020 = Path('C:/Users/keila/datos/ensayo_2020/oraculo')
MESES = (201907, 201908, 201909)
MESES_2020 = (202001, 202002, 202003, 202004)
ACTUAL = 3900                     # corte fijo propuesto antes (máximo de sep 2019, modelo del auto-research)
TOLERANCIA = 1_000_000            # "plano": N cuya suma suavizada queda a menos de 1 M de la máxima
GAN, COSTO = 1_072_500, -27_500
VENTANA = ev.VENTANA              # 2.001, la misma suavización que la meseta del juez


def curva(pred, clase):
    """Ganancia acumulada cruda para N = 1, 2, ..., ordenando por probabilidad (orden estable, como gan_corte)."""
    d = clase.merge(pred, on='numero_de_cliente').sort_values('prob', ascending=False, kind='stable')
    return np.cumsum(np.where(d['clase_ternaria'].to_numpy() == 'BAJA+2', GAN, COSTO))


def suavizar(c):
    return pd.Series(c).rolling(VENTANA, center=True, min_periods=1).mean().to_numpy()


def pred_4m(m):
    arr = np.load(PRED_4M / f'semillas_{m}.npy')
    ids = pd.read_csv(PRED_4M / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
    return pd.DataFrame({'numero_de_cliente': ids, 'prob': arr.mean(axis=0)})


def analizar(curvas, etiqueta):
    """curvas: {mes: curva cruda}. Devuelve el N de la suma y la comparación por mes."""
    largo = min(len(c) for c in curvas.values())          # los meses tienen distinta cantidad de clientes
    suaves = {m: suavizar(c)[:largo] for m, c in curvas.items()}
    suma = sum(suaves.values())
    n_suma = int(np.argmax(suma)) + 1
    n_suma_crudo = int(np.argmax(sum(c[:largo] for c in curvas.values()))) + 1
    dentro = np.where(suma >= suma.max() - TOLERANCIA)[0] + 1
    res = {'grupo': etiqueta, 'n_elegido': n_suma, 'n_elegido_crudo': n_suma_crudo,
           'plano_desde': int(dentro.min()), 'plano_hasta': int(dentro.max()),
           'suma_max': round(float(suma.max())), 'suma_en_3900': round(float(suma[ACTUAL - 1])), 'meses': {}}
    for m, s in suaves.items():
        n_opt = int(np.argmax(s)) + 1
        res['meses'][m] = {
            'n_optimo_mes': n_opt,
            'ganancia_optimo_mes': round(float(s[n_opt - 1])),
            'ganancia_n_elegido': round(float(s[n_suma - 1])),
            'ganancia_3900': round(float(s[ACTUAL - 1])),
            'pct_n_elegido': round(float(s[n_suma - 1] / s[n_opt - 1]), 4),
            'pct_3900': round(float(s[ACTUAL - 1] / s[n_opt - 1]), 4),
            'n_optimo_mes_crudo': int(np.argmax(curvas[m])) + 1,
        }
    return res, suaves


def mostrar(r):
    print(f"\n== {r['grupo']} ==")
    print(f"N elegido (suma suavizada): {r['n_elegido']:,}   (máximo crudo de la suma: {r['n_elegido_crudo']:,})")
    print(f"Plano (suma a < 1 M de la máxima): N de {r['plano_desde']:,} a {r['plano_hasta']:,}")
    print(f"Suma con N elegido: {r['suma_max']/1e6:.1f} M   con 3.900: {r['suma_en_3900']/1e6:.1f} M   "
          f"(diferencia {(r['suma_max']-r['suma_en_3900'])/1e6:.2f} M)")
    for m, x in r['meses'].items():
        print(f"  {m}: N óptimo {x['n_optimo_mes']:>6,}  óptimo {x['ganancia_optimo_mes']/1e6:6.1f} M | "
              f"N elegido {x['ganancia_n_elegido']/1e6:6.1f} M ({x['pct_n_elegido']:.1%}) | "
              f"3.900 {x['ganancia_3900']/1e6:6.1f} M ({x['pct_3900']:.1%})")


def main():
    clases = ri.clases_2019()
    curvas = {}
    for m in MESES:
        c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
        p = pred_4m(m)
        curvas[m] = curva(p, c)
        # control: el valor en 3.900 tiene que coincidir con gan_corte del juez
        assert curvas[m][ACTUAL - 1] == ts.gan_corte(p, c), f'{m}: no coincide con gan_corte'
    r2019, suaves = analizar(curvas, 'Juez 2019 (julio, agosto, septiembre) — DECIDE')
    mostrar(r2019)

    # Ruido: el mismo cálculo con cada semilla sola (en vez del promedio) muestra cuánto se mueve el N elegido
    por_semilla = []
    for i in range(10):
        cs = {}
        for m in MESES:
            c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
            ids = pd.read_csv(PRED_4M / f'clientes_{m}.csv').iloc[:, 0].to_numpy()
            prob = np.load(PRED_4M / f'semillas_{m}.npy')[i]
            cs[m] = curva(pd.DataFrame({'numero_de_cliente': ids, 'prob': prob}), c)
        por_semilla.append(analizar(cs, f'semilla {100 + i}')[0]['n_elegido'])
    r2019['n_elegido_por_semilla'] = por_semilla
    print(f"N elegido con cada semilla sola: {por_semilla}  (mediana {int(np.median(por_semilla)):,})")

    salida = {'2019': r2019}
    # Curvas de 2019 en un CSV cada 50 clientes, para graficar
    largo = min(len(s) for s in suaves.values())
    idx = np.arange(49, min(largo, 15000), 50)
    pd.DataFrame({'N': idx + 1, **{str(m): suaves[m][idx] for m in MESES},
                  'suma': sum(suaves[m][idx] for m in MESES)}).to_csv(AQUI / 'curvas_2019.csv', index=False)

    # 2020 exploratorio: no elige nada
    curvas20 = {}
    for m in MESES_2020:
        ruta = LISTAS_2020 / f'principal_{m}.csv'
        if not ruta.exists():
            continue
        p = pd.read_csv(ruta)[['numero_de_cliente', 'probabilidad']].rename(columns={'probabilidad': 'prob'})
        c = pd.read_parquet(ORACULO_2020 / f'clase_{m}.parquet')
        curvas20[m] = curva(p, c)
    if curvas20:
        r2020, _ = analizar(curvas20, '2020 enero-abril (exploratorio, NO decide)')
        mostrar(r2020)
        salida['2020_exploratorio'] = r2020

    (AQUI / 'resultado.json').write_text(json.dumps(salida, indent=2, ensure_ascii=False, default=int),
                                        encoding='utf-8')


if __name__ == '__main__':
    main()
