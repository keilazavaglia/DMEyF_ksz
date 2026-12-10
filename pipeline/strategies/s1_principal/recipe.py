"""S1 · Principal: el modelo 4m, reentrenado cada mes con los últimos 4 meses con clase. Escribe la salida.

Receta (todo elegido con datos 2019 en el auto-research; ver MODELO_VIGENTE.md y pipeline_0):
  - Variables r4m (features/build.py): 152 originales + lag 1 y 2 de todas + delta 1 y 2 RELATIVOS de los 73
    montos (602). Variables rotas (un solo valor para todos): valor del mes anterior (R1).
  - Positivas = BAJA+1 y BAJA+2; peso 2 a BAJA+2 (it. 69).
  - LightGBM con undersampling por árbol r = 0,1. Hiperparámetros del Optuna de 4 meses (entrena 201901–201904,
    valida 201906): 163 hojas, lr 0,0227, min_data_in_leaf 183, 275 árboles (params.json).
  - 10 semillas fijas (100–109), se promedian las probabilidades.
  - Cada mes M entrena con M-5 … M-2 (los últimos 4 meses con clase completa). 3 y 6 meses dieron peor en 2019.
  - Corte: el 3,1 % de clientes con más score (settings.share; calibrado con las curvas 2019 del 4m).

Reloj: corre primero, contra los 15 minutos. Antes de cada semilla mira el tiempo; si no llega, predice con las
que tiene (aviso). Si no entrenó ninguna, la salida la genera la S2 congelada (strategies/runner.py).
"""
from config import add_months, month_range
from strategies.core import Strategy

WINDOW = 4


class S1(Strategy):
    name = 's1_principal'
    title = 'S1 · Principal'
    label = 'S1 · Principal'
    short = 's1'
    bullets = ('Variables r4m: las 152 originales, lags 1 y 2 de todas y deltas 1 y 2 relativos de los 73 montos (602).',
               'Variables rotas (un solo valor para todos los clientes): valor del mes anterior de cada cliente.',
               'Positivos BAJA+1 y BAJA+2, con peso 2 a BAJA+2; LightGBM con undersampling del 10 % por árbol.',
               'Hiperparámetros del Optuna de 4 meses (entrena 2019-01 a 2019-04, valida 2019-06): 163 hojas, '
               '275 árboles.',
               '10 semillas fijas (100 a 109); se promedian las probabilidades.',
               'Producción: se reentrena cada mes con los últimos 4 meses con clase (M-5 a M-2). Genera la lista.')
    description = ('Modelo 4m: r4m (602 variables), rotas → valor del mes anterior, peso 2 a BAJA+2, undersampling '
                   '10 % por árbol, 10 semillas, reentrenado cada mes con los últimos 4 meses con clase.')
    feature_recipe = 'r4m'
    model_family = 'r4m'
    r = 0.1
    n_seeds = 10         # fijas (decisión de KSZ, 10/12/2026): también cuando es la principal
    max_seeds = 10

    def train_months(self, month):
        last = add_months(month, -2)
        return month_range(add_months(last, -(WINDOW - 1)), last)

    def backtest_months(self):
        # Predice 201911 y 201912 "como si el pipeline ya funcionara": con 202001 se mide 201911 y con 202002,
        # 201912. Así el reporte tiene ganancia real desde el primer mes de 2020.
        return [201911, 201912]
