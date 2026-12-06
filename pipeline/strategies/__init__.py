"""Estrategias. Para agregar una: una carpeta con recipe.py (una clase Strategy) + params.json y una línea en
REGISTRY. Cuáles corren y cuál es la elegida se elige en config/settings.py (strategies, champion)."""


def _registry():
    from .s1_principal.recipe import S1
    from .s2_congelada.recipe import S2
    from .s3_sombra.recipe import S3
    return {S1.name: S1, S2.name: S2, S3.name: S3}


def get_strategy(name: str, ctx):
    registry = _registry()
    if name not in registry:
        raise ValueError(f'Estrategia desconocida: {name}. Disponibles: {list(registry)}')
    return registry[name](ctx)


def all_strategies():
    return _registry()
