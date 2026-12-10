"""S2 · Congelada: la receta de la S1, entrenada UNA sola vez con 201906–201909 y nunca reentrenada.

Para qué sirve:
  - Respaldo (el lugar de la Fallback de Jaqui): si la S1 falla o no llega a entrenar ninguna semilla, la salida sale
    de la S2. No entrena en producción: predice en segundos.
  - Control: responde con datos "¿sirve reentrenar cada mes?" (el tablero compara su ganancia real con la de la S1).

Por qué 201906–201909 (decisión de KSZ, 06/12/2026): son 4 meses, como la ventana de la S1, y dejan octubre 2019
limpio (reservado para medir una sola vez el modelo final). Pendiente: probar 201907–201910.

Comparte modelos con la S1: el modelo que la S1 entrena para predecir 201911 usa los mismos meses (201906–09), así
que es el mismo archivo y no se entrena dos veces.
"""
from config import Outcome, month_range
from strategies.core import Strategy

TRAIN = month_range(201906, 201909)


class S2(Strategy):
    name = 's2_congelada'
    title = 'S2 · Congelada'
    label = 'S2 · Congelada'
    short = 's2'
    bullets = ('La misma receta de la S1: variables r4m, peso 2 a BAJA+2, hiperparámetros y corte.',
               'Entrenada una sola vez con 2019-06 a 2019-09 (4 meses, como la ventana de la S1); no se reentrena.',
               '10 semillas (100 a 109), entrenadas una sola vez en `train`.',
               'Respaldo: genera la lista si la S1 falla o no llega a entrenar ninguna semilla a tiempo.',
               'Control: muestra cuánto aporta reentrenar cada mes.')
    description = ('La receta de la S1 entrenada una sola vez con 201906–201909 y nunca reentrenada. '
                   'Respaldo si la S1 falla.')
    feature_recipe = 'r4m'
    model_family = 'r4m'      # la misma familia que la S1
    r = 0.1
    retrains = False
    n_seeds = 10

    def catalog(self):
        # Misma receta que la S1: lee sus parámetros (así no pueden quedar distintos por error).
        from strategies.s1_principal.recipe import S1
        c = dict(S1(self.ctx).catalog())
        c['strategy'] = self.name
        c['train_months'] = TRAIN
        return c

    def train_months(self, month):
        return TRAIN

    def backtest_months(self):
        return [201911, 201912]

    def offline_steps(self):
        return [('s2_entrenar_modelo_congelado', 'strategies',
                 'Entrena las 10 semillas de la S2 con 201906–201909 (receta de la S1)', step_train_static)]


def step_train_static(ctx) -> Outcome:
    s2 = S2(ctx)
    ms = s2.models_for(TRAIN)
    if not ms.trained_now:
        return Outcome(f'Modelos 201906–201909 ya guardados ({len(ms.boosters)} semillas); se reutilizan.',
                       reused=True)
    per_seed = sum(ms.seed_seconds) / len(ms.seed_seconds)
    return Outcome(f'{len(ms.boosters)} semillas con 201906–201909 ({ms.train_rows:,} filas): '
                   f'{per_seed:,.0f} s por semilla.')
