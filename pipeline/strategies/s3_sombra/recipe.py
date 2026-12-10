"""S3 · Sombra: una receta distinta a la S1, con los montos corregidos por la mediana del mes. Retadora.

Corre siempre, después de escribir la salida y dentro de los 15 minutos (hasta 8 semillas; si no entran, usa las
que llegó a entrenar y deja un aviso). Su lista no se entrega: se compara en el reporte. Si en 2020 la S1 se
degrada y la sombra no (por ejemplo, con inflación fuerte), el reporte lo muestra, y la regla de cambio de
principal (strategies/selection.py) puede pasarla a principal.

Receta:
  - Variables 'sombra' (features/build.py): cada monto ÷ mediana de su variable en el mes; 152 + lag 1 y 2 +
    delta 1 y 2 ABSOLUTOS de todas (760). Rotas: valor del mes anterior (R1), igual que la S1.
  - Positivas = BAJA+1 y BAJA+2, todas con peso 1. Undersampling r = 0,1.
  - Hiperparámetros del Optuna de 4 meses para la sombra (auto_research/sombra_optuna_4m: entrena 201901–201904,
    valida 201906): 115 hojas, lr 0,0146, min_data_in_leaf 85, 342 árboles. En el juez de 2019 (jul–sep) le ganaron
    a los del baseline por 6,4 M por mes.
  - Hasta 8 semillas (100–107), decisión de KSZ del 10/12/2026 por tiempo. Ventana de 4 meses (M-5 … M-2).
"""
from config import add_months, month_range
from strategies.core import Strategy

WINDOW = 4


class S3(Strategy):
    name = 's3_sombra'
    title = 'S3 · Sombra'
    label = 'S3 · Sombra'
    short = 's3'
    bullets = ('Variables sombra: cada monto dividido por la mediana de su variable en el mes (corrige inflación), '
               'con lags y deltas absolutos de todas (760).',
               'Variables rotas: valor del mes anterior de cada cliente, igual que la S1.',
               'Positivos BAJA+1 y BAJA+2, sin peso extra; LightGBM con undersampling del 10 % por árbol.',
               'Hiperparámetros de su propio Optuna de 4 meses (entrena 2019-01 a 2019-04, valida 2019-06): '
               '115 hojas, 342 árboles.',
               'Hasta 8 semillas (100 a 107): las que entren antes de los 14,5 minutos.',
               'Producción: se reentrena cada mes con los últimos 4 meses con clase, después de entregar la lista.')
    description = ('Montos ÷ mediana del mes, lags y deltas absolutos de todas (760 variables), rotas → valor del mes '
                   'anterior, hiperparámetros de su Optuna de 4 meses, hasta 8 semillas, reentrenada cada mes con los '
                   'últimos 4 meses con clase.')
    feature_recipe = 'sombra'
    model_family = 'sombra'
    r = 0.1
    n_seeds = 8
    max_seeds = 8

    def train_months(self, month):
        last = add_months(month, -2)
        return month_range(add_months(last, -(WINDOW - 1)), last)

    def backtest_months(self):
        return [201911, 201912]
