"""Estrategias. Cada una es una carpeta con recipe.py (una clase Strategy, strategies/core.py) y su params.json.

Registradas (las únicas que el pipeline carga), decisión de KSZ del 10/12/2026:
  s1_principal/  S1 · Principal: modelo 4m reentrenado cada mes; genera la lista.
  s2_congelada/  S2 · Congelada: la receta de la S1 entrenada una vez con 201906–201909; respaldo si la S1 falla.
  s3_sombra/     S3 · Sombra: montos ÷ mediana del mes, hiperparámetros propios; retadora, se compara en el reporte.
Cuáles corren, cuál es la principal, la retadora y el respaldo se fijan en config/settings.py.

Las estrategias del pipeline de Jaqui (Base, Completa, Fallback y descartadas) se sacaron de esta copia el 10/12/2026
(no las usa: el original intacto está en py/pipeline_1)."""


def _registry():
    from .s1_principal.recipe import S1
    from .s2_congelada.recipe import S2
    from .s3_sombra.recipe import S3
    return {c.name: c for c in (S1, S2, S3)}


def get_strategy(name: str, ctx):
    registry = _registry()
    if name not in registry:
        raise ValueError(f'Estrategia desconocida: {name}. Disponibles: {list(registry)}')
    return registry[name](ctx)


def all_strategies():
    return _registry()
