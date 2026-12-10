"""Ingeniería de variables, mes a mes. Cada mes se calcula UNA sola vez, cuando entra, y queda guardado:

  store/features/reparado/<m>.parquet    capa 1: el mes con las variables rotas reparadas. La comparten
                                         todas las recetas.
  store/features/<receta>/<m>.parquet    capa 2: las variables finales de la receta (lo que lee LightGBM)

Para el mes m solo hacen falta las capas reparadas de m-1 y m-2, que ya están guardadas desde que entraron.
El MISMO código arma los meses de entrenamiento y el mes nuevo: no hay dos implementaciones que puedan diferir.

Recetas (las funciones son copia fiel del auto-research; tests/comparar_investigacion.py lo controla):
  r4m     S1 y S2 (modelo 4m): las 152 originales + lag 1 y 2 de todas + delta 1 y 2 RELATIVOS solo de los 73
          montos: (actual - anterior) / |anterior|, vacío si el anterior es 0 o falta. 602 variables.
          Origen: armar_variables de auto_research/iteraciones/073/script.py.
  sombra  S3: cada monto dividido por la mediana de esa variable en su propio mes (si la mediana es 0, la mediana
          de |x| de los distintos de 0; si no hay, 1), y después las 152 + lag 1 y 2 + delta 1 y 2 ABSOLUTOS de
          todas. 760 variables. Origen: transformar_montos de auto_research/inflacion/a_mediana/script.py y
          armar_variables de auto_research/baseline_ksz.py.

R1 (decisión de KSZ del 03/12/2026): cada variable rota del mes toma el valor del mismo cliente en el mes
anterior, ya reparado. Desde el 06/12/2026, como en el pipeline de Jaqui: las rotas se detectan con su regla (un
solo valor para todos) y el valor se arrastra sin tope (MAX_CHAINED = None). Cliente sin mes anterior: vacío.
Va antes de lags, deltas y de dividir por la mediana, así los meses siguientes leen el valor reparado en sus lags.
Qué variables están rotas lo decide quality/ (perfil del mes, tabla column_profile).

Reemplaza el build.py de Jaqui (DuckDB, montos a percentil): en la PC de KSZ sus recetas tardaban 12–15 min por
mes; estas, ≈ 23 s. Se usa pandas para poder copiar tal cual las funciones ya verificadas del auto-research.
Copiado de pipeline_0/features/build.py (10/12/2026); la lista de montos sale de config/esquema_2019.json.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from config import StopRun, add_months, log
from storage import commit, tmp_path, write_text_atomic

KEYS = ('numero_de_cliente', 'foto_mes')
# Lista fija de los 73 montos (la misma del auto-research y de pipeline_0), versionada en git.
SCHEMA_2019 = Path(__file__).resolve().parent.parent / 'config' / 'esquema_2019.json'
LAGS = (1, 2)
DELTAS = (1, 2)
# Reparación de rotas como la de Jaqui (decisión de KSZ, 06/12/2026): arrastra el último valor sano SIN tope.
# Con un número (p. ej. 4, nuestra R1 del auto-research) desde ese mes seguido de rotura la variable queda vacía.
MAX_CHAINED = None
RECIPES = ('r4m', 'sombra')


# ------------------------------------------------------------------------------------------------
# Las dos recetas (copia del auto-research; solo cambia que los montos salen de la lista fija)
# ------------------------------------------------------------------------------------------------
def _previous(months_df, m, k, columns, index):
    prev = add_months(m, -k)
    if prev in months_df:
        return months_df[prev][columns].astype('float32').reindex(index)
    return pd.DataFrame(np.nan, index=index, columns=columns, dtype='float32')


def variables_r4m(months_df: dict, m: int, money: list) -> pd.DataFrame:
    """Receta del modelo 4m (= 73): originales + lags + deltas relativos de los montos."""
    base = months_df[m]
    columns = [c for c in base.columns if c not in KEYS]
    current = base[columns].astype('float32')
    money = [c for c in columns if c in set(money)]
    parts = [current]
    for k in sorted(set(LAGS) | set(DELTAS)):
        previous = _previous(months_df, m, k, columns, current.index)
        if k in LAGS:
            parts.append(previous.add_suffix(f'_lag{k}'))
        if k in DELTAS:
            delta = current - previous
            base_prev = previous[money].abs()
            delta[money] = (delta[money] / base_prev.where(base_prev > 0)).astype('float32')
            parts.append(delta[money].add_suffix(f'_delta{k}'))
    return pd.concat(parts, axis=1)


def divide_by_median(df: pd.DataFrame, money: list) -> pd.DataFrame:
    """Sombra: cada monto / mediana de la variable en el mes (solo datos del propio mes, sin clase)."""
    df = df.copy()
    for c in money:
        if c not in df.columns:
            continue
        x = df[c].astype('float64')
        med = x.median()
        if not med or np.isnan(med):
            med = x.abs().where(x != 0).median()
        if not med or np.isnan(med):
            med = 1.0
        df[c] = (x / abs(med)).astype('float32')
    return df


def variables_sombra(months_df: dict, m: int, money: list) -> pd.DataFrame:
    """Receta de la sombra (baseline, iteración 0): originales + lags + deltas absolutos, sobre montos ÷ mediana."""
    months_df = {k: divide_by_median(v, money) for k, v in months_df.items()}
    base = months_df[m]
    columns = [c for c in base.columns if c not in KEYS]
    current = base[columns].astype('float32')
    parts = [current]
    for k in sorted(set(LAGS) | set(DELTAS)):
        previous = _previous(months_df, m, k, columns, current.index)
        if k in LAGS:
            parts.append(previous.add_suffix(f'_lag{k}'))
        if k in DELTAS:
            parts.append((current - previous).add_suffix(f'_delta{k}'))
    return pd.concat(parts, axis=1)


@lru_cache(maxsize=1)
def money_list() -> list:
    """Los 73 montos de referencia (config/esquema_2019.json, armado con 2019 en pipeline_0)."""
    return json.loads(SCHEMA_2019.read_text(encoding='utf-8'))['money']


BUILDERS = {'r4m': variables_r4m, 'sombra': variables_sombra}


# ------------------------------------------------------------------------------------------------
# Capas guardadas
# ------------------------------------------------------------------------------------------------
def final_path(store, recipe: str, m: int):
    return store.features_path(recipe, m)


def _check_spec(store, recipe: str, spec: dict):
    """Si la receta cambia, los archivos viejos no sirven: hay que avisar en vez de mezclarlos."""
    path = store.root / 'features' / recipe / 'receta.json'
    if path.exists():
        if json.loads(path.read_text(encoding='utf-8')) != spec:
            raise StopRun(f'La receta de variables "{recipe}" cambió respecto de lo guardado. '
                          f'Usar otro nombre de receta o borrar store/features/{recipe}/.')
    else:
        write_text_atomic(path, json.dumps(spec, indent=2))


def _write(df: pd.DataFrame, path):
    tmp = tmp_path(path)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(df, preserve_index=False), tmp, compression='zstd')
    commit(tmp, path)


def _read_indexed(path) -> pd.DataFrame:
    return pd.read_parquet(path).set_index('numero_de_cliente')


def broken_of(db, m: int) -> list[str]:
    return [r[0] for r in db.query('SELECT variable FROM column_profile WHERE month=? AND broken=1', (m,))]


def build_repaired(ctx, m: int) -> list[str]:
    """Capa 1 del mes m (y de los anteriores que falten). Devuelve las variables reparadas en m."""
    store, db = ctx.store, ctx.db
    path = store.repaired_path(m)
    if path.exists():
        return broken_of(db, m)
    if not db.query('SELECT 1 FROM column_profile WHERE month=? LIMIT 1', (m,)):
        raise StopRun(f'El mes {m} no tiene perfil de calidad: no se sabe qué variables están rotas')
    prev = add_months(m, -1)
    if store.has_month(prev) and not store.repaired_path(prev).exists():
        build_repaired(ctx, prev)                  # el arreglo encadena meses: primero el anterior
    raw = pd.read_parquet(store.raw_path(m))
    broken = broken_of(db, m)
    if broken:
        raw = raw.set_index('numero_de_cliente')
        prev_df = _read_indexed(store.repaired_path(prev)) if store.repaired_path(prev).exists() else None
        for v in broken:
            # cuántos meses seguidos lleva rota (contando este)
            run, mm = 1, prev
            while MAX_CHAINED is not None and v in broken_of(db, mm) and run <= MAX_CHAINED:
                run, mm = run + 1, add_months(mm, -1)
            if prev_df is None or (MAX_CHAINED is not None and run > MAX_CHAINED):
                raw[v] = np.nan
            else:
                raw[v] = prev_df[v].reindex(raw.index).astype('float64')
        raw = raw.reset_index()
        log.info(f'{m}: {len(broken)} variables rotas reparadas con el valor del mes anterior')
    _write(raw.sort_values('numero_de_cliente'), path)
    return broken


def build_month(ctx, recipe: str, m: int) -> bool:
    """Asegura las variables finales de la receta para el mes m. Devuelve True si las calculó."""
    store = ctx.store
    if recipe not in BUILDERS:
        raise StopRun(f'Receta de variables desconocida: {recipe}')
    money = money_list()
    _check_spec(store, recipe, {'version': 1, 'recipe': recipe, 'lags': list(LAGS), 'deltas': list(DELTAS),
                                'money': money, 'broken_rule': 'regla de Jaqui; valor reparado del mes anterior, tope ' + str(MAX_CHAINED)})
    if final_path(store, recipe, m).exists():
        return False
    if not store.has_month(m):
        raise StopRun(f'Falta el mes {m} en la historia para calcular variables')
    months_df = {}
    for k in (2, 1, 0):
        mm = add_months(m, -k)
        if store.has_month(mm):
            build_repaired(ctx, mm)
            months_df[mm] = _read_indexed(store.repaired_path(mm))
    X = BUILDERS[recipe](months_df, m, money)
    X = X.sort_index().copy()            # copy(): una sola tabla en memoria (evita el aviso de pandas y es más rápido)
    X.insert(0, 'foto_mes', np.int32(m))
    X = X.reset_index()
    _write(X, final_path(store, recipe, m))
    return True
