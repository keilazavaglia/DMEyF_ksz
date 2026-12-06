"""S3 · sombra: el baseline (iteración 0 del auto-research) + R1 + montos ÷ mediana del mes, reentrenada cada mes.

Siempre corre (pedido de KSZ), después de escribir la salida; su lista no se entrega, se compara en el reporte.

Para qué sirve: es una receta DISTINTA a la principal (otras variables, otros hiperparámetros, montos corregidos
por inflación dividiendo por la mediana del mes). Si en 2020 la principal se degrada y la sombra no, el reporte
lo muestra. En 2019 la sombra + R1 quedó 14 M debajo de la principal; en 2020 no está medida con R1.

Receta:
  - Variables 'sombra': cada monto ÷ mediana de su mes; 152 + lag 1 y 2 + delta 1 y 2 absolutos de todas (760).
  - Positivas = BAJA+1 y BAJA+2, todas con peso 1. Undersampling r = 0,1.
  - Hiperparámetros del baseline (auto_research/hiperparametros_base.json): 24 hojas, lr 0,0140, 505 árboles.
  - 10 semillas (100–109). Ventana de 4 meses (M-5 … M-2), igual que S1.
Pendiente (KSZ, 06/12): re-ajustar sus hiperparámetros con 4 meses, DESPUÉS de probar la productiva.
"""
from config import add_months, month_range
from strategies.base import Strategy

WINDOW = 4


class S3(Strategy):
    name = 's3_sombra'
    title = 'S3 · Sombra (baseline + R1 + ÷ mediana)'
    description = ('Baseline (iteración 0) con R1 y montos divididos por la mediana del mes; lags y deltas '
                   'absolutos de todas las variables; reentrenada cada mes con los últimos 4 meses con clase.')
    question = '¿Una receta distinta, corregida por inflación, aguanta mejor 2020?'
    feature_recipe = 'sombra'
    model_family = 'sombra'

    def train_months(self, month):
        last = add_months(month, -2)
        return month_range(add_months(last, -(WINDOW - 1)), last)

    def backtest_months(self):
        return [201911, 201912]
