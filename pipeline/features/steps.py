"""Pasos de variables del orquestador: las de la historia 2019 (setup) y las del mes que acaba de entrar (run),
para cada receta en uso. Cada mes queda guardado en store/features/<receta>/<m>.parquet."""
import time

from config import Outcome, log, month_range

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
                   + (f' Reparadas con el valor del mes anterior: {", ".join(broken)}.' if broken else ''), reused=reused)


def history_features(ctx) -> Outcome:
    """(setup) Variables de 201901–201912 para cada receta, mes por mes y guardadas (igual que un mes de 2020)."""
    s = ctx.settings
    months = month_range(s.history_first_month, s.history_last_month)
    msgs, built_any = [], False
    for recipe in _recipes(ctx):
        t0, n = time.perf_counter(), 0
        for m in months:
            ctx.progress(f'{recipe}: {m}')
            n += build_month(ctx, recipe, m)
        built_any |= n > 0
        msgs.append(f'{recipe}: {n} meses calculados ({time.perf_counter() - t0:,.0f} s)')
        log.info(msgs[-1])
    return Outcome('Variables de la historia — ' + '; '.join(msgs) + '.', reused=not built_any)