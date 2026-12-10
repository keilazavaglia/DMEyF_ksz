"""Pasos de calidad de datos.

  perfilar_historia   (setup)  perfil de cada mes de 2019, referencia de rotas y del PSI (201901–201910)
  chequear_columnas   (run)    están todas las columnas originales, sobran columnas, valores que no son números
  chequear_contenido  (run)    perfil del mes, variables rotas, faltantes inesperados, PSI contra la referencia

Qué decide cada chequeo (ninguno frena el mes):
  - Falta una columna original: se crea vacía y se avisa; es grave si es de las 20 más importantes del modelo.
  - Sobra una columna: se ignora y se avisa.
  - Valores que no son números en una columna numérica: quedan vacíos y se avisa.
  - Variable rota (regla de Jaqui: un solo valor para todos los clientes, cuando en 2019 variaba): se avisa (grave
    si es de las 20 más importantes) y se repara con el valor del mes anterior del mismo cliente (features/build.py),
    en las tres estrategias.
  - Faltantes inesperados (10 puntos más que el máximo de 2019): solo se avisa; LightGBM los maneja.
  - PSI alto: se avisa. Los montos cambian por la inflación: es esperable que tengan PSI alto.

Adaptado del pipeline de Jaqui. Cambios nuestros: la lista FIJA de montos (del esquema) y el perfil guarda también
el % de clientes con valor distinto de 0 (para revisar después nuestro detector, quality/profile.py).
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


def profile_history(ctx) -> Outcome:
    """(setup) Perfil de cada mes de 2019, referencia de rotas (varies_share) y del PSI (201901–201910), y variables
    rotas de cada mes de la historia con la regla de Jaqui. Igual que su perfilar_historia."""
    s, store, db = ctx.settings, ctx.store, ctx.db
    names = qp.variables(store.read_schema())
    months = [m for m in store.months() if m <= s.history_last_month]
    ref_months = [m for m in months if m <= s.reference_last_month]
    existing = {r[0] for r in db.query('SELECT DISTINCT month FROM column_profile')}
    ref = qp.load_reference(store)
    if ref and ref['months'] == ref_months and 'varies_share' in ref and set(months) <= existing:
        return Outcome('Perfil de la historia ya calculado; se reutiliza.', reused=True)

    con = ctx.duckdb()
    rel = lambda m: f"read_parquet('{store.raw_path(m).as_posix()}')"
    profiles = {}
    for m in months:
        profiles[m], _ = qp.profile(con, rel(m), names)
    varies = qp.broken_reference(profiles)
    psi_ref = qp.psi_reference(con, [store.raw_path(m).as_posix() for m in ref_months], names)
    qp.save_reference(store, varies, psi_ref, ref_months)
    summary = []
    for m in months:
        n_rows = con.execute(f'SELECT count(*) FROM {rel(m)}').fetchone()[0]
        psis = qp.month_psi(con, rel(m), psi_ref)
        rows = [{'month': m, 'variable': v, 'n_distinct': nd, 'missing_share': ms, 'nonzero_share': nz,
                 'n_rows': n_rows, 'broken': int(qp.is_broken(nd, varies.get(v, 0))), 'psi': psis.get(v)}
                for v, (nd, ms, nz) in profiles[m].items()]
        db.replace_rows('column_profile', {'month': m}, rows)
        broken = [r['variable'] for r in rows if r['broken']]
        if broken:
            summary.append(f'{m}: {", ".join(broken)}')
            ctx.db.add_alert(ctx.run_id, m, 'info', 'variables_rotas',
                             f'Historia {m}: {len(broken)} variables rotas (un solo valor para todos los clientes); '
                             f'se reparan con el valor del mes anterior: {", ".join(broken)}', None)
    con.close()
    return Outcome(f'Perfil de {len(months)} meses; referencia del PSI {ref_months[0]}–{ref_months[-1]}. '
                   + ('Rotas en la historia: ' + '; '.join(summary) + '.' if summary else 'Sin variables rotas.'))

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
    if ref is None or 'varies_share' not in ref:
        # No frena el mes (decisión de KSZ): sin referencia no se pueden marcar rotas, pero la salida sale igual.
        ctx.alert('grave', 'referencia_calidad', 'Falta la referencia de calidad (¿no se corrió `main.py setup`?): '
                  'este mes no se controlan variables rotas ni PSI.')
        ref = {'varies_share': {}, 'psi': {}}
    psis = qp.month_psi(con, 'nuevo', ref['psi']) if ref['psi'] else {}

    rows = [{'month': m, 'variable': v, 'n_distinct': nd, 'missing_share': ms, 'nonzero_share': nz,
             'n_rows': n_rows, 'broken': int(qp.is_broken(nd, ref['varies_share'].get(v, 0))), 'psi': psis.get(v)}
            for v, (nd, ms, nz) in prof.items()]
    db.replace_rows('column_profile', {'month': m}, rows)
    important = important_variables(db, ctx.settings.champion)

    broken = [r['variable'] for r in rows if r['broken']]
    ctx.state['broken'] = broken
    if broken:
        grave = [v for v in broken if v in important]
        ctx.alert('grave' if grave else 'aviso', 'variables_rotas',
                  f'{len(broken)} variables rotas (un solo valor para todos los clientes); se reparan con el valor '
                  f'del mes anterior: {", ".join(broken)}'
                  + (f'. Entre las más importantes del modelo: {", ".join(grave)}' if grave else ''))

    # Faltantes inesperados (Jaqui): 10 puntos más de vacíos que el máximo de 2019. Solo avisa, no repara.
    history_missing = {v: mx for v, mx in db.query(
        'SELECT variable, max(missing_share) FROM column_profile WHERE month <= ? GROUP BY 1',
        (ctx.settings.history_last_month,))}
    jumps = [r for r in rows if not r['broken']
             and r['missing_share'] > history_missing.get(r['variable'], 0) + MISSING_JUMP]
    if jumps:
        ctx.alert('aviso', 'faltantes_inesperados',
                  'Más vacíos que en toda la historia 2019 (solo aviso, no se reparan): ' + ', '.join(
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
                   + f'; faltantes inesperados: {len(jumps)}; PSI > {qp.PSI_STRONG}: {len(strong)}.')