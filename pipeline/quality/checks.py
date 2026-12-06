"""Pasos de calidad de datos.

  referencia_psi      (train)  tramos del PSI con 201901–201910 y PSI de cada mes de la historia
  chequear_columnas   (run)    están todas las columnas originales, sobran columnas, valores que no son números
  chequear_contenido  (run)    perfil del mes, variables rotas, faltantes inesperados, PSI contra la referencia

Qué decide cada chequeo:
  - Falta una columna original: se crea vacía y se avisa; es grave si es de las 20 más importantes del modelo.
  - Sobra una columna: se ignora y se avisa.
  - Valores que no son números en una columna numérica: quedan vacíos y se avisa.
  - Variable rota (nuestro detector, quality/profile.py): se avisa (grave si es de las 20 más importantes) y se
    repara con el valor del mes anterior del mismo cliente (R1, features/build.py), en las tres estrategias.
  - Faltantes inesperados (10 puntos más que el máximo de los meses anteriores): se avisa; LightGBM los maneja.
  - PSI alto: se avisa (solo cuando ya existe la referencia, es decir, después de `train`). Los montos cambian
    por la inflación: es esperable que tengan PSI alto.

Adaptado del pipeline de Jaqui. Cambios nuestros: el detector de rotas, la lista FIJA de montos (del esquema),
y el perfil se calcula mes a mes a medida que entra cada mes (también los de 2019).
"""
from config import Outcome, log

from . import profile as qp

TOP_IMPORTANT = 20
MISSING_JUMP = 0.10


def money_columns(store) -> set:
    """Montos: la lista fija de 2019 guardada en el esquema (no se reconoce por el prefijo del nombre)."""
    return set(store.read_schema()['money'])


def important_variables(db, strategy: str, n=TOP_IMPORTANT) -> set:
    """Las n variables originales más importantes del último modelo de la estrategia (si ya hay uno).
    Una variable cuenta si ella o alguno de sus lags/deltas está entre las más importantes."""
    rows = db.query('SELECT variable, gain FROM importance WHERE strategy = ? AND month = '
                    '(SELECT max(month) FROM importance WHERE strategy = ?) ORDER BY gain DESC', (strategy, strategy))
    out = []
    for var, _ in rows:
        base = var.rsplit('_', 1)[0] if var.rsplit('_', 1)[-1] in ('lag1', 'lag2', 'delta1', 'delta2') else var
        if base not in out:
            out.append(base)
    return set(out[:n])


def psi_reference_step(ctx) -> Outcome:
    """Referencia del PSI con los meses 2019 que tienen clase completa (201901–201910) y PSI de la historia."""
    s, store, db = ctx.settings, ctx.store, ctx.db
    names = qp.variables(store.read_schema())
    months = [m for m in store.months() if m <= s.history_last_month]
    ref_months = [m for m in months if m <= s.reference_last_month]
    ref = qp.load_reference(store)
    if ref and ref['months'] == ref_months:
        return Outcome('Referencia del PSI ya calculada; se reutiliza.', reused=True)
    if not ref_months:
        return Outcome('Todavía no hay meses de referencia para el PSI.')
    con = ctx.duckdb()
    psi_ref = qp.psi_reference(con, [store.raw_path(m).as_posix() for m in ref_months], names)
    qp.save_reference(store, psi_ref, ref_months)
    for m in months:
        psis = qp.month_psi(con, f"read_parquet('{store.raw_path(m).as_posix()}')", psi_ref)
        db.con.executemany('UPDATE column_profile SET psi=? WHERE month=? AND variable=?',
                           [(p, m, v) for v, p in psis.items()])
    con.close()
    return Outcome(f'Referencia del PSI: {ref_months[0]}–{ref_months[-1]}; PSI recalculado en {len(months)} meses.')


def check_columns(ctx) -> Outcome:
    """Arma la tabla `nuevo` con exactamente las columnas y tipos de la referencia."""
    con, store = ctx.state['con'], ctx.store
    schema = store.read_schema()
    expected = [c['name'] for c in schema['columns']]
    types = {c['name']: c['type'] for c in schema['columns']}
    received = [r[0] for r in con.execute('DESCRIBE entrada').fetchall()]
    missing = [c for c in expected if c not in received]
    extra = [c for c in received if c not in expected and c != 'clase_ternaria']
    important = important_variables(ctx.db, ctx.settings.champion)

    if 'clase_ternaria' in received:
        ctx.alert('aviso', 'columnas_sobrantes', 'El archivo trae clase_ternaria: se ignora (el mes llega sin clase)')
    if missing:
        grave = [c for c in missing if c in important]
        ctx.alert('grave' if grave else 'aviso', 'columnas_faltantes',
                  f'Faltan {len(missing)} columnas originales; se crean vacías: {", ".join(missing)}'
                  + (f'. Entre las más importantes del modelo: {", ".join(grave)}' if grave else ''))
    if extra:
        ctx.alert('aviso', 'columnas_sobrantes', f'Columnas que no estaban en la historia, se ignoran: {", ".join(extra)}')

    select, failures = [], []
    for c in expected:
        if c in received:
            select.append(f'TRY_CAST("{c}" AS {types[c]}) AS "{c}"')
            failures.append(f'count(*) FILTER (WHERE "{c}" IS NOT NULL AND TRY_CAST("{c}" AS {types[c]}) IS NULL)')
        else:
            select.append(f'CAST(NULL AS {types[c]}) AS "{c}"')
    con.execute(f'CREATE OR REPLACE TABLE nuevo AS SELECT {", ".join(select)} FROM entrada '
                f'ORDER BY TRY_CAST(numero_de_cliente AS BIGINT)')
    present = [c for c in expected if c in received]
    bad = con.execute(f'SELECT {", ".join(failures)} FROM entrada').fetchone() if failures else []
    bad = {c: n for c, n in zip(present, bad) if n}
    if bad:
        ctx.alert('aviso', 'valores_no_numericos',
                  'Valores que no son números (quedan vacíos): ' + ', '.join(f'{c} ({n:,})' for c, n in bad.items()))
    con.execute('DROP TABLE entrada')
    return Outcome(f'{len(expected)} columnas esperadas; faltan {len(missing)}, sobran {len(extra)}, '
                   f'columnas con valores no numéricos: {len(bad)}.')


def check_content(ctx) -> Outcome:
    con, store, db, m = ctx.state['con'], ctx.store, ctx.db, ctx.month
    names = qp.variables(store.read_schema())
    prof, n_rows = qp.profile(con, 'nuevo', names)
    ref = qp.load_reference(store)
    psis = qp.month_psi(con, 'nuevo', ref['psi']) if ref else {}

    broken = qp.detect_broken({v: p[2] for v, p in prof.items()}, n_rows, qp.healthy_history(db, m))
    rows = [{'month': m, 'variable': v, 'n_distinct': nd, 'missing_share': ms, 'nonzero_share': nz,
             'n_rows': n_rows, 'broken': int(v in broken), 'psi': psis.get(v)}
            for v, (nd, ms, nz) in prof.items()]
    db.replace_rows('column_profile', {'month': m}, rows)
    important = important_variables(db, ctx.settings.champion)

    ctx.state['broken'] = broken
    if broken:
        grave = [v for v in broken if v in important]
        ctx.alert('grave' if grave else 'aviso', 'variables_rotas',
                  f'{len(broken)} variables rotas (casi sin clientes con valor, contra su nivel normal); se reparan '
                  f'con el valor del mes anterior: {", ".join(broken)}'
                  + (f'. Entre las más importantes del modelo: {", ".join(grave)}' if grave else ''))

    history_missing = {v: mx for v, mx in db.query(
        'SELECT variable, max(missing_share) FROM column_profile WHERE month < ? GROUP BY 1', (m,))}
    jumps = [r for r in rows if history_missing and not r['broken']
             and r['missing_share'] > history_missing.get(r['variable'], 0) + MISSING_JUMP]
    if jumps:
        ctx.alert('aviso', 'faltantes_inesperados',
                  'Más vacíos que en todos los meses anteriores: ' + ', '.join(
                      f"{r['variable']} ({r['missing_share']:.0%})" for r in jumps))

    strong = sorted([r for r in rows if (r['psi'] or 0) > qp.PSI_STRONG and not r['broken']],
                    key=lambda r: -r['psi'])
    if strong:
        money = money_columns(store)
        n_money = sum(r['variable'] in money for r in strong)
        top = ', '.join(f"{r['variable']} ({r['psi']:.2f})" for r in strong[:15])
        ctx.alert('aviso', 'drift_psi',
                  f'{len(strong)} variables con PSI > {qp.PSI_STRONG} contra 2019 ({n_money} en pesos, esperable por '
                  f'inflación). Las mayores: {top}')
    log.info(f'Contenido {m}: {len(broken)} rotas, {len(jumps)} con faltantes inesperados, {len(strong)} con PSI alto')
    return Outcome(f'Variables rotas: {len(broken)}' + (f' ({", ".join(broken)})' if broken else '')
                   + f'; faltantes inesperados: {len(jumps)}; PSI > {qp.PSI_STRONG}: '
                   + (f'{len(strong)}.' if ref else 'sin referencia todavía (se arma en `train`).'))
