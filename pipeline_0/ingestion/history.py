"""Pasos de ingesta del flujo setup: dejar el almacén listo y cargar la historia 2019 de una vez.

  preparar_almacen  copia el esquema congelado de 2019 (columnas, tipos, lista fija de montos) al almacén
  cargar_historia   el archivo crudo de la competencia -> un parquet por mes, 201901–201912

Como en el pipeline de Jaqui (decisión de KSZ, 06/12/2026): la historia 2019 se carga de una vez con `setup`, y por
input/ entran solo los meses de 2020, de a uno. Las clases de 2019 se calculan después por presencia
(ingestion/labels.py): con 2019 solo, 201911 sabe quién es BAJA+1 pero no BAJA+2 (se completa cuando entra 202001)
y 201912 no tiene clase (se completa con 202002).

Cambios nuestros respecto de la carga de Jaqui:
  - columnas y tipos salen del esquema congelado (config/esquema_2019.json), los mismos que se exigen a cada mes de
    2020: así 2019 y 2020 quedan guardados exactamente igual (Jaqui los tomaba de read_csv_auto del crudo);
  - numero_de_cliente pasa por el mismo control que los meses de 2020 (ingestion/ids.py): notación científica ->
    entero, ilegibles a cuarentena, repetidos -> la primera fila. Jaqui frenaba si había repetidos;
  - clase_ternaria del crudo se ignora: la clase se recalcula por presencia.
"""
import json
from pathlib import Path

from config import Outcome, StopRun, log, month_range, timed
from storage import commit, tmp_path, write_text_atomic

from .ids import clean_ids
from .monthly import NULL_STRINGS


def ensure_schema(ctx) -> bool:
    """Copia el esquema congelado al almacén si todavía no está. Devuelve True si lo copió."""
    store, s = ctx.store, ctx.settings
    if store.read_schema() is not None:
        return False
    src = s.path(s.schema_file)
    if not src.exists():
        raise StopRun(f'Falta el esquema congelado {src}: correr tools/esquema_2019.py (ver README).')
    schema = json.loads(src.read_text(encoding='utf-8'))
    for key in ('columns', 'money'):
        if key not in schema:
            raise StopRun(f'El esquema {src} no tiene "{key}"')
    store.write_schema(schema)
    return True


def prepare_store(ctx) -> Outcome:
    copied = ensure_schema(ctx)
    # Las carpetas de entrada y salida también se crean acá (si se configuran fuera de la carpeta del pipeline,
    # por ejemplo en config/pc_ksz.json, no existen de antemano).
    ctx.settings.input_path.mkdir(parents=True, exist_ok=True)
    ctx.settings.output_path.mkdir(parents=True, exist_ok=True)
    schema = ctx.store.read_schema()
    n = len(schema['columns'])
    return Outcome(f'Esquema {"copiado al almacén" if copied else "ya estaba en el almacén"}: {n} columnas, '
                   f'{len(schema["money"])} montos (lista fija).', reused=not copied)


def load_history(ctx) -> Outcome:
    s, store = ctx.settings, ctx.store
    source = Path(ctx.args['history_file']).expanduser().resolve()
    if not source.exists():
        raise StopRun(f'No existe el archivo de historia: {source}')
    expected = month_range(s.history_first_month, s.history_last_month)
    spec = {'source': source.name, 'source_bytes': source.stat().st_size, 'months': expected}
    spec_path = store.root / 'historia' / 'carga_2019.json'
    if spec_path.exists() and json.loads(spec_path.read_text(encoding='utf-8')) == spec \
            and all(store.has_month(m) for m in expected):
        return Outcome(f'Historia ya cargada ({expected[0]}–{expected[-1]}); se reutiliza.', reused=True)

    schema = store.read_schema()
    names = [c['name'] for c in schema['columns']]
    types = {c['name']: c['type'] for c in schema['columns']}
    con = ctx.duckdb()
    src = source.as_posix()
    nulls = ', '.join(f"'{x}'" for x in NULL_STRINGS)
    with timed('historia: lectura del archivo crudo'):
        # all_varchar: todo se lee como texto y se convierte después con los tipos del esquema (igual que 2020)
        con.execute(f"""CREATE TABLE crudo0 AS
                        SELECT *, row_number() OVER () AS _fila
                        FROM read_csv('{src}', header=true, all_varchar=true, nullstr=[{nulls}])
                        WHERE TRY_CAST(foto_mes AS INTEGER) BETWEEN {expected[0]} AND {expected[-1]}""")
    received = [r[0] for r in con.execute('DESCRIBE crudo0').fetchall() if r[0] != '_fila']
    for key in ('numero_de_cliente', 'foto_mes'):
        if key not in received:
            raise StopRun(f'El archivo de historia no tiene la columna clave {key}')
    found = [r[0] for r in con.execute('SELECT DISTINCT TRY_CAST(foto_mes AS INTEGER) FROM crudo0 ORDER BY 1')
             .fetchall()]
    if found != expected:
        raise StopRun(f'La historia debería tener los meses {expected[0]}–{expected[-1]} completos; '
                      f'faltan {sorted(set(expected) - set(found))}')

    kept = clean_ids(ctx, con, 'crudo0', 'crudo1', check_scientific=False)
    con.execute('DROP TABLE crudo0')

    missing = [c for c in names if c not in received]
    extra = [c for c in received if c not in names and c != 'clase_ternaria']
    if missing:
        ctx.alert('aviso', 'columnas_faltantes', f'Historia: faltan {len(missing)} columnas del esquema; se crean '
                  f'vacías: {", ".join(missing)}')
    if extra:
        ctx.alert('aviso', 'columnas_sobrantes', f'Historia: columnas fuera del esquema, se ignoran: {", ".join(extra)}')
    select, failures, present = [], [], []
    for c in names:
        if c in received:
            select.append(f'TRY_CAST("{c}" AS {types[c]}) AS "{c}"')
            failures.append(f'count(*) FILTER (WHERE "{c}" IS NOT NULL AND TRY_CAST("{c}" AS {types[c]}) IS NULL)')
            present.append(c)
        else:
            select.append(f'CAST(NULL AS {types[c]}) AS "{c}"')
    bad = con.execute(f'SELECT {", ".join(failures)} FROM crudo1').fetchone()
    bad = {c: n for c, n in zip(present, bad) if n}
    if bad:
        ctx.alert('aviso', 'valores_no_numericos', 'Historia: valores que no son números (quedan vacíos): '
                  + ', '.join(f'{c} ({n:,})' for c, n in bad.items()))
    con.execute(f'CREATE TABLE crudo AS SELECT {", ".join(select)} FROM crudo1')
    con.execute('DROP TABLE crudo1')

    with timed('historia: un parquet por mes'):
        for m in expected:
            path = store.raw_path(m)
            tmp = tmp_path(path)
            tmp.parent.mkdir(parents=True, exist_ok=True)
            con.execute(f"COPY (SELECT * FROM crudo WHERE foto_mes = {m} ORDER BY numero_de_cliente) "
                        f"TO '{tmp.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            commit(tmp, path)
            write_text_atomic(path.with_suffix('.json'), json.dumps({'sha256': None, 'file': source.name,
                                                                     'rows': kept.get(m, 0)}))
    con.close()
    write_text_atomic(spec_path, json.dumps(spec))
    total = sum(kept.values())
    log.info('Filas por mes: ' + ', '.join(f'{m}: {kept.get(m, 0):,}' for m in expected))
    return Outcome(f'{len(expected)} meses cargados ({expected[0]}–{expected[-1]}), {total:,} filas, '
                   f'{len(names)} columnas del esquema.')
