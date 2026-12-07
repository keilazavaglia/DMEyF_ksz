"""Modelo 4m SIN las 21 variables del punto ciego de R1 (ni valor, ni lags, ni deltas). Plan y regla en plan.md.

Reutiliza rechequeo_4m/correr.py (lectura, entrenamiento, control, juez); solo filtra columnas al armar las
variables cuando corre esta variante. Referencia: modelo 4m guardado (10 semillas 100-109), juez jul/ago/sep 2019.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/sin_punto_ciego_4m/correr.py
"""
import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent

spec = importlib.util.spec_from_file_location('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

VARIANTE = 'sin_punto_ciego'
SALIDA = Path('C:/Users/keila/datos/sin_punto_ciego_4m')
LISTA = [l.strip() for l in (RAIZ / 'punto_ciego_r1' / 'lista_punto_ciego.txt').read_text(encoding='utf-8').splitlines()
         if l.strip() and not l.startswith('#')]
assert len(LISTA) == 21, len(LISTA)

armar_original = rc.mod.armar_variables
activa = {'on': False}               # solo filtra mientras entrena la variante (el control usa el 4m completo)


def de_la_lista(col):
    return any(col == v or col.startswith(v + '_') for v in LISTA)


def armar_variables(meses_df, x):
    X = armar_original(meses_df, x)
    if activa['on']:
        X = X[[c for c in X.columns if not de_la_lista(c)]]
    return X


rc.mod.armar_variables = armar_variables


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rc.rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    print('Hiperparámetros del modelo 4m:', rc.HP, 'árboles', rc.ARBOLES, flush=True)
    print('Variables que se sacan:', ', '.join(LISTA), flush=True)
    rc.SALIDA = SALIDA
    rc.control(clases, rotas)
    activa['on'] = True
    rc.entrenar(VARIANTE, clases, rotas, SALIDA / VARIANTE)
    f = rc.o4.informe(f'modelo 4m {VARIANTE}', SALIDA / VARIANTE, rc.REFERENCIA, clases)
    (AQUI / 'resultado.json').write_text(json.dumps({VARIANTE: f}, indent=1, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in rc.ts.MESES)
    print(f'{VARIANTE}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
          f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f}',
          flush=True)


if __name__ == '__main__':
    main()
