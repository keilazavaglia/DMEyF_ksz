"""Pasos de ingesta del flujo mensual (run).

  leer_archivo        chequeos del archivo: nombre, ya procesado, meses anteriores, un solo mes, repetidos
  agregar_a_historia  escribe el mes (ya chequeado) en store/historia/crudo/<m>.parquet

Decisiones (también en el README):
  - El nombre no es <yyyymm>.csv                     -> se detiene.
  - El archivo ya se procesó                          -> se detiene (salvo --force).
  - Ya hay meses posteriores en la historia           -> se detiene (no se reescribe el pasado).
  - Faltan M-1 o M-2 en la historia                   -> se detiene: sin ellos no hay lags ni clases.
  - foto_mes trae otros meses además de M             -> se quedan las filas de M y se avisa.
  - foto_mes no trae M                                -> se detiene.
  - Clientes repetidos                                -> se queda la primera fila de cada cliente y se avisa (grave).
  - numero_de_cliente vacío, no numérico o con decimales -> se detiene (cambio nuestro; antes se descartaba).
  - numero_de_cliente en notación científica (4.8e+07) -> se lee como entero; si no estaba en el mes
    anterior, aviso para revisar que no haya perdido dígitos (cambio nuestro).
  - Meses 201901 y 201902: no tienen anteriores; la historia arranca ahí (cambio nuestro).
"""
import hashlib
import json
import re
from pathlib import Path

from config import Outcome, StopRun, add_months, log
from storage import commit, tmp_path, write_text_atomic

NAME_RE = re.compile(r'^(\d{6})\.csv$')
NULL_STRINGS = ['', 'NA', 'NaN', 'nan', 'NULL', 'null']


def month_from_name(path: Path) -> int | None:
    m = NAME_RE.match(path.name)
    if not m:
        return None
    month = int(m.group(1))
    return month if 1 <= month % 100 <= 12 else None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def new_files(input_dir: Path, db) -> list[Path]:
    """Archivos de input/ que todavía no se procesaron, en orden de mes."""
    files = sorted(input_dir.glob('*.csv'), key=lambda p: (month_from_name(p) or 0, p.name))
    return [p for p in files if not db.file_processed(sha256(p))]


def read_file(ctx) -> Outcome:
    store, db, m = ctx.store, ctx.db, ctx.month
    path = Path(ctx.args['input_file'])
    force = ctx.args.get('force', False)
    if month_from_name(path) is None:
        raise StopRun(f'El nombre "{path.name}" no es <yyyymm>.csv')
    if store.read_schema() is None:
        from .history import ensure_schema
        ensure_schema(ctx)
    sha = ctx.state['sha256'] = sha256(path)
    done = db.file_processed(sha)
    if done and not force:
        raise StopRun(f'Este archivo ya se procesó ({done[0]}, mes {done[1]}, el {done[2]}). Usar --force para repetir.')
    later = [x for x in store.months() if x > m]
    if later:
        raise StopRun(f'La historia ya tiene meses posteriores a {m} ({later}): no se reescribe el pasado.')
    if store.has_month(m):
        meta = _raw_meta(store, m)
        if meta.get('sha256') != sha and not force:
            raise StopRun(f'El mes {m} ya está en la historia, cargado desde otro archivo. Usar --force para reemplazarlo.')
    # Cambio nuestro: la historia 2019 entra de a un mes desde 201901, así que los dos primeros meses no tienen
    # anteriores. Solo se exige m-1 y m-2 cuando son meses de la historia permitida o posteriores.
    first = ctx.settings.history_first_month
    missing = [add_months(m, -k) for k in (2, 1)
               if add_months(m, -k) >= first and not store.has_month(add_months(m, -k))]
    if missing:
        raise StopRun(f'Faltan los meses anteriores {missing}: hay que procesar los meses en orden '
                      f'(sin ellos no se pueden calcular lags ni clases).')

    con = ctx.duckdb()
    nulls = ', '.join(f"'{x}'" for x in NULL_STRINGS)
    con.execute(f"""CREATE TABLE entrada0 AS SELECT *, row_number() OVER () AS _fila
                    FROM read_csv('{path.as_posix()}', header=true, delim=',', all_varchar=true, nullstr=[{nulls}])""")
    cols = [r[0] for r in con.execute('DESCRIBE entrada0').fetchall()]
    if len(cols) <= 2:
        raise StopRun('El archivo tiene una sola columna: ¿el separador no es coma?')
    for key in ('numero_de_cliente', 'foto_mes'):
        if key not in cols:
            raise StopRun(f'Falta la columna clave {key}')
    found = dict(con.execute('SELECT TRY_CAST(foto_mes AS INTEGER), count(*) FROM entrada0 GROUP BY 1').fetchall())
    if m not in found:
        raise StopRun(f'El archivo se llama {m}.csv pero foto_mes trae {sorted(k for k in found if k)}')
    others = {k: v for k, v in found.items() if k != m}
    if others:
        ctx.alert('aviso', 'varios_meses', f'El archivo trae filas de otros meses, se descartan: '
                  + ', '.join(f'{k} ({v:,} filas)' for k, v in sorted(others.items(), key=lambda x: str(x[0]))))

    # numero_de_cliente (cambio nuestro). Puede venir en notación científica ('4.8e+07'): se lee como decimal
    # y se pasa a entero. Si un id no se puede leer o tiene decimales, el mes se DETIENE (el código original
    # descartaba esas filas en silencio, y esos clientes desaparecían de la salida sin aviso).
    con.execute(f"""CREATE TABLE entrada1 AS SELECT *, TRY_CAST(numero_de_cliente AS DOUBLE) AS _id_dec
                    FROM entrada0 WHERE TRY_CAST(foto_mes AS INTEGER) = {m}""")
    bad = con.execute("""SELECT count(*) FILTER (WHERE _id_dec IS NULL),
                                count(*) FILTER (WHERE _id_dec IS NOT NULL AND _id_dec <> floor(_id_dec)),
                                count(*) FILTER (WHERE _id_dec IS NOT NULL AND (_id_dec <= 0 OR _id_dec >= 9e15))
                         FROM entrada1""").fetchone()
    if any(bad):
        raise StopRun(f'numero_de_cliente ilegible: {bad[0]:,} vacíos o no numéricos, {bad[1]:,} con decimales, '
                      f'{bad[2]:,} fuera de rango. No se procesa el mes.')
    sci = [int(r[0]) for r in con.execute(
        "SELECT CAST(_id_dec AS BIGINT) FROM entrada1 WHERE numero_de_cliente ILIKE '%e%'").fetchall()]
    if sci:
        prev = add_months(m, -1)
        unknown = sci
        if store.has_month(prev):
            known = {int(r[0]) for r in con.execute(
                f"SELECT numero_de_cliente FROM read_parquet('{store.raw_path(prev).as_posix()}') "
                f"WHERE numero_de_cliente IN ({', '.join(map(str, sci))})").fetchall()}
            unknown = [x for x in sci if x not in known]
        msg = (f'{len(sci)} ids en notación científica, leídos como entero: '
               f'{", ".join(map(str, sci[:10]))}{" …" if len(sci) > 10 else ""}.')
        if unknown:
            # Un número largo escrito como 4.8e+07 pierde dígitos: si el id no estaba el mes anterior puede ser
            # otro cliente redondeado. Se avisa para revisarlo a mano.
            ctx.alert('aviso', 'ids_notacion_cientifica', msg + f' No estaban en el mes anterior (revisar que no '
                      f'hayan perdido dígitos): {", ".join(map(str, unknown[:10]))}')
        else:
            ctx.alert('info', 'ids_notacion_cientifica', msg + ' Todos estaban en el mes anterior.')

    con.execute(f"""CREATE TABLE entrada AS
                    SELECT * EXCLUDE (_fila, _id_dec, numero_de_cliente),
                           CAST(CAST(_id_dec AS BIGINT) AS VARCHAR) AS numero_de_cliente
                    FROM entrada1
                    QUALIFY row_number() OVER (PARTITION BY CAST(_id_dec AS BIGINT) ORDER BY _fila) = 1""")
    n_month = found[m]
    n = con.execute('SELECT count(*) FROM entrada').fetchone()[0]
    if n < n_month:
        ctx.alert('grave', 'clientes_repetidos', f'{n_month - n:,} filas con cliente repetido; '
                  f'se queda la primera de cada cliente')
    con.execute('DROP TABLE entrada0')
    con.execute('DROP TABLE entrada1')
    ctx.state['con'] = con
    ctx.state['rows'] = n
    return Outcome(f'{path.name}: {n:,} clientes del mes {m}, {len(cols) - 1} columnas.')


def _raw_meta(store, m) -> dict:
    p = store.raw_path(m).with_suffix('.json')
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


def append_month(ctx) -> Outcome:
    store, m, con = ctx.store, ctx.month, ctx.state['con']
    sha = ctx.state['sha256']
    path = store.raw_path(m)
    force = ctx.args.get('force', False)
    if path.exists() and _raw_meta(store, m).get('sha256') == sha and not force:
        return Outcome(f'El mes {m} ya estaba en la historia (corrida anterior cortada); se reutiliza.', reused=True)
    if path.exists():
        _invalidate(ctx, m)
    tmp = tmp_path(path)
    con.execute(f"COPY (SELECT * FROM nuevo ORDER BY numero_de_cliente) TO '{tmp.as_posix()}' "
                f"(FORMAT PARQUET, COMPRESSION ZSTD)")
    commit(tmp, path)
    write_text_atomic(path.with_suffix('.json'), json.dumps({'sha256': sha, 'file': Path(ctx.args['input_file']).name,
                                                             'rows': ctx.state['rows']}))
    con.close()
    ctx.state.pop('con')
    return Outcome(f'Mes {m} agregado a la historia ({ctx.state["rows"]:,} filas).')


def _invalidate(ctx, m):
    """--force sobre un mes ya cargado: se borra todo lo que se calculó a partir de él."""
    store = ctx.store
    for p in list(store.root.glob(f'features/*/*/{m}.parquet')) + list(store.root.glob(f'scores/*/{m}.parquet')):
        p.unlink()
    for table in ('predictions', 'real_metrics', 'profit_curves', 'importance'):
        ctx.db.replace_rows(table, {'month': m}, [])
    log.warning(f'Mes {m} reemplazado: se borraron sus variables y predicciones')
