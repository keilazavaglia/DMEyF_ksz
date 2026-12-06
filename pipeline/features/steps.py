"""Paso de variables del orquestador: las del mes que acaba de entrar, para cada receta en uso."""
from config import Outcome

from .build import build_month, broken_of


def _recipes(ctx):
    from strategies import get_strategy
    return sorted({get_strategy(n, ctx).feature_recipe for n in ctx.settings.strategies})


def month_features(ctx) -> Outcome:
    msgs = []
    for recipe in _recipes(ctx):
        built = build_month(ctx, recipe, ctx.month)
        msgs.append(f'{recipe}: {"calculadas" if built else "ya estaban"}')
    reused = all('ya estaban' in x for x in msgs)
    broken = broken_of(ctx.db, ctx.month)
    return Outcome(f'Variables de {ctx.month} — ' + ', '.join(msgs) + '.'
                   + (f' Reparadas con el mes anterior (R1): {", ".join(broken)}.' if broken else ''), reused=reused)
