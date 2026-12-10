"""S1 · principal: el modelo 4m + R1, reentrenado cada mes con una ventana móvil de 4 meses. Escribe la salida.

Receta (todo elegido con datos 2019 en el auto-research; ver MODELO_VIGENTE.md):
  - Variables r4m: 152 originales + lag 1 y 2 + delta 1 y 2 relativos de los 73 montos (602). Rotas: R1.
  - Positivas = BAJA+1 y BAJA+2; peso 2 a BAJA+2 (it. 69, +3,7 M).
  - LightGBM con undersampling por árbol r = 0,1; hiperparámetros buscados con Optuna por ganancia con la misma
    ventana de 4 meses (auto_research/optuna_4meses: 163 hojas, lr 0,0227, min_data_in_leaf 183, 275 árboles).
  - 10 semillas (100–109), se promedian las probabilidades.
  - Cada mes M entrena con M-5 … M-2 (los últimos 4 meses con clase completa). 3 y 6 meses dieron peor en 2019.
"""
from config import add_months, month_range
from strategies.base import Strategy

WINDOW = 4


class S1(Strategy):
    name = 's1_principal'
    title = 'S1 · Principal (4m + R1, reentrenada)'
    description = ('Variables rotas → valor del mes anterior (R1); 152 + lags 1-2 + deltas relativos de montos; '
                   'peso 2 a BAJA+2; undersampling 10 % por árbol; hiperparámetros 4m; 10 semillas; '
                   'reentrenada cada mes con los últimos 4 meses con clase (M-5 … M-2).')
    question = 'Nuestra mejor receta, la que manda la lista.'
    feature_recipe = 'r4m'
    model_family = 'r4m'

    def train_months(self, month):
        last = add_months(month, -2)
        return month_range(add_months(last, -(WINDOW - 1)), last)

    def backtest_months(self):
        # Predice noviembre y diciembre 2019 "como si el pipeline ya funcionara": con 202001 se mide 201911 y con
        # 202002, 201912. Así el reporte tiene ganancia real desde el primer mes de 2020.
        return [201911, 201912]
