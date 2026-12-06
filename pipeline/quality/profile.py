"""Perfil de las variables de un mes y PSI contra los meses de referencia.

- Perfil: para cada variable, cuántos valores distintos tiene en el mes y qué parte está vacía.
- Variable rota en un mes: nuestro detector de perfil (ver detect_broken, más abajo).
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


# ---- Detector de variables rotas (NUESTRO, reemplaza al de Jaqui) ----
# Calibrado solo con 2019 y congelado (decisión de KSZ del 03/12/2026; ensayo_2020/rotas.py en el auto-research).
# Una variable está rota en el mes m si su % de clientes con valor distinto de 0 cae a menos del 2 % de su "nivel
# normal" (mediana de ese % en los últimos 6 meses SANOS anteriores a m) y ese nivel equivale a >= 1.000 clientes.
# Solo usa meses anteriores a m: funciona igual cargando la historia de a un mes. Un mes roto no entra en el nivel.
# Ejemplo: mrentabilidad tiene valor en ~95 % de los clientes; un mes con 0 en todos se marca. Visa_delinquency
# vale ~1 % normalmente: su 0 habitual no dispara nada. El de Jaqui (un solo valor para todos) no ve roturas
# parciales (por ejemplo, una variable que queda con valor en el 0,5 % de los clientes).
BROKEN_DROP = 0.02
BROKEN_MIN_CLIENTS = 1000
BROKEN_WINDOW = 6


def detect_broken(nonzero: dict, n_rows: int, healthy_history: dict) -> list[str]:
    """nonzero: {variable: % con valor ≠ 0 en el mes}; healthy_history: {variable: [% de los meses sanos
    anteriores, en orden]}. Devuelve las variables rotas del mes."""
    out = []
    for v, x in nonzero.items():
        prev = healthy_history.get(v, [])[-BROKEN_WINDOW:]
        if not prev:
            continue
        level = float(np.median(prev))
        if x < BROKEN_DROP * level and level * n_rows >= BROKEN_MIN_CLIENTS:
            out.append(v)
    return out


def healthy_history(db, month: int) -> dict:
    """{variable: [% con valor ≠ 0 de los meses anteriores a `month` en que no estaba rota]} desde la base."""
    out = {}
    for v, x in db.query('SELECT variable, nonzero_share FROM column_profile WHERE month < ? AND broken = 0 '
                         'AND nonzero_share IS NOT NULL ORDER BY month', (month,)):
        out.setdefault(v, []).append(x)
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


def save_reference(store, psi_ref: dict, months: list[int]):
    write_text_atomic(store.root / 'referencia' / 'calidad.json', json.dumps({'months': months, 'psi': psi_ref}))


def load_reference(store) -> dict | None:
    path = store.root / 'referencia' / 'calidad.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
