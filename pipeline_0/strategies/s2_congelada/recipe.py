"""S2 · congelada: la misma receta de S1, entrenada UNA sola vez con 201906–201909 y nunca reentrenada.

Para qué sirve:
  - Control: responde con datos "¿sirve reentrenar cada mes?" (el dashboard compara su ganancia real con la de S1).
  - Respaldo: si S1 falla o no le alcanza el tiempo para ninguna semilla, la salida sale de S2 (no entrena en
    producción: predice en segundos).

Por qué 201906–201909 (decisión de KSZ, 06/12/2026): son 4 meses, como la ventana de S1, y dejan octubre 2019
limpio (reservado para medir una sola vez el modelo final). Pendiente: probar 201907–201910 después de la
primera corrida productiva.

Comparte modelos con S1: el modelo que S1 entrena para predecir 201911 usa los mismos meses (201906–09), así que
es el mismo archivo y no se entrena dos veces.
"""
from config import Outcome, month_range
from strategies.base import Strategy

TRAIN = month_range(201906, 201909)


class S2(Strategy):
    name = 's2_congelada'
    title = 'S2 · Congelada (4m + R1, 201906–201909)'
    description = ('La receta de S1 entrenada una sola vez con 201906–201909 y nunca reentrenada. '
                   'Respaldo si S1 falla.')
    question = '¿Sirve reentrenar cada mes?'
    feature_recipe = 'r4m'
    model_family = 'r4m'      # la misma familia que S1
    retrains = False

    def catalog(self):
        # Misma receta que S1: lee sus parámetros (así no pueden quedar distintos por error).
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
                 'Entrena las semillas de S2 con 201906–201909 (receta de S1)', step_train_static)]


def step_train_static(ctx) -> Outcome:
    s2 = S2(ctx)
    ms = s2.models_for(TRAIN)
    if not ms.trained_now:
        return Outcome(f'Modelos 201906–201909 ya guardados ({len(ms.boosters)} semillas); se reutilizan.',
                       reused=True)
    per_seed = sum(ms.seed_seconds) / len(ms.seed_seconds)
    return Outcome(f'{len(ms.boosters)} semillas con 201906–201909 ({ms.train_rows:,} filas): '
                   f'{per_seed:,.0f} s por semilla.')
