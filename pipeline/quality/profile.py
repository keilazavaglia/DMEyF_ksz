"""Perfil de las variables de un mes y PSI contra los meses de referencia.

- Perfil: para cada variable, cuántos valores distintos tiene en el mes y qué parte está vacía.
- Variable rota en un mes: regla de Jaqui (un solo valor para todos los clientes; ver is_broken, más abajo).
- PSI (Population Stability Index): compara la distribución de la variable en el mes contra la de los meses
  de referencia (201901–201910, los meses con los que se definieron las estrategias), en 10 tramos por
  cuantiles + un tramo para los vacíos. Los tramos se calculan una sola vez y se guardan. Cuanto más alto,
  más cambió la variable: < 0,10 estable; 0,10–0,25 cambio moderado; > 0,25 cambio fuerte.
"""
import json

import numpy as np

from storage import write_text_atomic

KEY_COLS = ('numero_de_cliente', 'foto_mes')
PSI_BINS = 10
PSI_EPS = 1e-4
PSI_MODERATE = 0.10
PSI_STRONG = 0.25


def variables(schema: dict) -> list[str]:
    return [c['name'] for c in schema['columns'] if c['name'] not in KEY_COLS]


def profile(con, relation: str, names: list[str]) -> tuple[dict, int]:
    """({variable: (n_distinct, missing_share, nonzero_share)}, filas) de una tabla o parquet de DuckDB (un mes).
    nonzero_share = parte de los clientes con valor distinto de 0 y no vacío (lo usa el detector de rotas)."""
    parts = []
    for c in names:
        parts += [f'count(DISTINCT "{c}")', f'count(*) FILTER (WHERE "{c}" IS NULL)',
                  f'count(*) FILTER (WHERE coalesce("{c}", 0) <> 0)']
    row = con.execute(f'SELECT count(*), {", ".join(parts)} FROM {relation}').fetchone()
    n = row[0]
    return ({c: (row[1 + 3 * i], row[2 + 3 * i] / n if n else 0.0, row[3 + 3 * i] / n if n else 0.0)
             for i, c in enumerate(names)}, n)


# ---- Variables rotas: regla de Jaqui (decisión de KSZ, 06/12/2026) ----
# Una variable está rota en el mes si tiene UN SOLO valor para todos los clientes (todo 0, todo igual o todo vacío)
# y en la historia 2019 normalmente tiene más de uno (en al menos la mitad de los meses). La referencia
# (varies_share) se calcula una vez en setup con 201901–201912 y queda guardada.
def broken_reference(history_profiles: dict) -> dict:
    """Qué parte de los meses de la historia tiene más de un valor, por variable."""
    out = {}
    months = list(history_profiles)
    for var in next(iter(history_profiles.values())):
        out[var] = sum(history_profiles[m][var][0] >= 2 for m in months) / len(months)
    return out


def is_broken(n_distinct: int, varies_share: float) -> bool:
    return n_distinct <= 1 and varies_share >= 0.5


# ---- PARA REVISAR DESPUÉS (no se usa): nuestro detector de perfil ----
# Calibrado con 2019 en el auto-research (03/12/2026). Rota si el % de clientes con valor distinto de 0 cae a menos
# del 2 % de su nivel normal (mediana de los últimos 6 meses sanos anteriores) y ese nivel es >= 1.000 clientes.
# Ve roturas parciales que la regla de Jaqui no ve. Pendiente (DISENO_PIPELINE.md, puntos a revisar): calibrar un
# umbral más bajo y una regla aparte para vacíos de golpe. El perfil sigue guardando nonzero_share para eso.
BROKEN_DROP = 0.02
BROKEN_MIN_CLIENTS = 1000
BROKEN_WINDOW = 6


def detect_broken_perfil(nonzero: dict, n_rows: int, healthy_history: dict) -> list[str]:
    out = []
    for v, x in nonzero.items():
        prev = healthy_history.get(v, [])[-BROKEN_WINDOW:]
        if not prev:
            continue
        level = float(np.median(prev))
        if x < BROKEN_DROP * level and level * n_rows >= BROKEN_MIN_CLIENTS:
            out.append(v)
    return out

# ---- PSI ----
def psi_reference(con, raw_files: list[str], names: list[str]) -> dict:
    files = ', '.join(f"'{f}'" for f in raw_files)
    ref = {}
    for c in names:
        values = con.execute(f'SELECT "{c}"::DOUBLE FROM read_parquet([{files}])').fetchnumpy()
        v = next(iter(values.values()))
        v = np.asarray(v.filled(np.nan) if hasattr(v, 'filled') else v, dtype=float)
        ok = v[~np.isnan(v)]
        if len(ok) == 0:
            continue
        edges = np.unique(np.quantile(ok, np.linspace(0, 1, PSI_BINS + 1)[1:-1]))
        shares = _bin_shares(v, edges)
        ref[c] = {'edges': edges.tolist(), 'shares': shares.tolist()}
    return ref


def _bin_shares(v: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Proporción de valores en cada tramo; el último lugar es el tramo de vacíos."""
    nan = np.isnan(v)
    idx = np.searchsorted(edges, v[~nan], side='right')
    counts = np.bincount(idx, minlength=len(edges) + 1).astype(float)
    counts = np.append(counts, nan.sum())
    return counts / max(len(v), 1)


def psi(v: np.ndarray, ref: dict) -> float:
    actual = _bin_shares(np.asarray(v, dtype=float), np.asarray(ref['edges']))
    expected = np.asarray(ref['shares'])
    a, e = np.maximum(actual, PSI_EPS), np.maximum(expected, PSI_EPS)
    return float(np.sum((a - e) * np.log(a / e)))


def month_psi(con, relation: str, ref: dict) -> dict:
    cols = list(ref)
    select = ', '.join(f'"{c}"::DOUBLE AS "{c}"' for c in cols)
    arrays = con.execute(f'SELECT {select} FROM {relation}').fetchnumpy()
    out = {}
    for c in cols:
        v = arrays[c]
        v = np.asarray(v.filled(np.nan) if hasattr(v, 'filled') else v, dtype=float)
        out[c] = psi(v, ref[c])
    return out


def save_reference(store, broken_ref: dict, psi_ref: dict, months: list[int]):
    write_text_atomic(store.root / 'referencia' / 'calidad.json',
                      json.dumps({'months': months, 'varies_share': broken_ref, 'psi': psi_ref}))


def load_reference(store) -> dict | None:
    path = store.root / 'referencia' / 'calidad.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
