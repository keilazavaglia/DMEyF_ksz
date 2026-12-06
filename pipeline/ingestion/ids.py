"""Control de numero_de_cliente, compartido por la carga de 2019 (setup) y por cada mes de 2020 (run).

Regla (decisión de KSZ, 06/12/2026): un id malo NUNCA frena el mes. Se corrige lo que se puede y lo demás se
aparta con alerta, sin perder nada en silencio:
  - id en notación científica o con ".0" ('4.8e+07', '48000000.0'): se lee como número y se pasa a entero.
  - id vacío, con texto, con decimales de verdad (12.5) o fuera de rango: la fila no se puede contestar (la
    salida pide un id válido). Se aparta a store/cuarentena/<mes>.csv, tal como vino, con alerta grave.
  - id repetido dentro del mes: queda la primera fila del archivo y se avisa (grave).
El pipeline de Jaqui descartaba las dos últimas en silencio (TRY_CAST ... IS NOT NULL y QUALIFY): el resultado
para el resto del mes es el mismo, pero acá queda la alerta y el archivo con lo apartado.
"""
from config import add_months


def clean_ids(ctx, con, src: str, dest: str, check_scientific: bool) -> dict:
    """Lee la tabla `src` (numero_de_cliente como texto, foto_mes, _fila) y crea `dest` con numero_de_cliente
    entero en texto, sin filas ilegibles ni repetidas. Devuelve {mes: filas que quedaron}."""
    store = ctx.store
    con.execute(f"""CREATE OR REPLACE TABLE _ids AS
                    SELECT *, TRY_CAST(numero_de_cliente AS DOUBLE) AS _id_dec,
                           TRY_CAST(foto_mes AS INTEGER) AS _mes FROM {src}""")
    bad_where = '_id_dec IS NULL OR _id_dec <> floor(_id_dec) OR _id_dec <= 0 OR _id_dec >= 9e15'

    # 1. Filas con id ilegible -> cuarentena (un archivo por mes, con las columnas tal como vinieron)
    for m, n in con.execute(f'SELECT _mes, count(*) FROM _ids WHERE {bad_where} GROUP BY 1 ORDER BY 1').fetchall():
        path = store.root / 'cuarentena' / f'{m}.csv'
        path.parent.mkdir(parents=True, exist_ok=True)
        con.execute(f"COPY (SELECT * EXCLUDE (_fila, _id_dec, _mes) FROM _ids WHERE _mes = {m} AND ({bad_where}) "
                    f"ORDER BY _fila) TO '{path.as_posix()}' (HEADER, DELIMITER ',')")
        examples = [r[0] for r in con.execute(f'SELECT numero_de_cliente FROM _ids WHERE _mes = {m} AND ({bad_where}) '
                                              f'ORDER BY _fila LIMIT 5').fetchall()]
        ctx.alert('grave', 'ids_ilegibles',
                  f'{m}: {n:,} filas con numero_de_cliente vacío, con texto, con decimales o fuera de rango; no se '
                  f'pueden predecir y se apartan a {path.name} en store/cuarentena/ (el resto del mes sigue). '
                  f'Ejemplos: {", ".join(repr(x) for x in examples)}')

    # 2. Ids en notación científica: se leen bien como entero, pero un número largo escrito así puede haber
    #    perdido dígitos. Si el id no estaba el mes anterior, se avisa para revisarlo a mano.
    if check_scientific:
        for m in [r[0] for r in con.execute('SELECT DISTINCT _mes FROM _ids').fetchall()]:
            sci = [int(r[0]) for r in con.execute(
                f"SELECT CAST(_id_dec AS BIGINT) FROM _ids WHERE _mes = {m} AND numero_de_cliente ILIKE '%e%' "
                f"AND NOT ({bad_where})").fetchall()]
            if not sci:
                continue
            prev = add_months(m, -1)
            unknown = sci
            if store.has_month(prev):
                known = {int(r[0]) for r in con.execute(
                    f"SELECT numero_de_cliente FROM read_parquet('{store.raw_path(prev).as_posix()}') "
                    f"WHERE numero_de_cliente IN ({', '.join(map(str, sci))})").fetchall()}
                unknown = [x for x in sci if x not in known]
            msg = (f'{m}: {len(sci)} ids en notación científica, leídos como entero: '
                   f'{", ".join(map(str, sci[:10]))}{" …" if len(sci) > 10 else ""}.')
            if unknown:
                ctx.alert('aviso', 'ids_notacion_cientifica', msg + f' No estaban en el mes anterior (revisar que no '
                          f'hayan perdido dígitos): {", ".join(map(str, unknown[:10]))}')
            else:
                ctx.alert('info', 'ids_notacion_cientifica', msg + ' Todos estaban en el mes anterior.')

    # 3. Repetidos: queda la primera fila de cada cliente en cada mes
    con.execute(f"""CREATE OR REPLACE TABLE {dest} AS
                    SELECT * EXCLUDE (_fila, _id_dec, _mes, numero_de_cliente),
                           CAST(CAST(_id_dec AS BIGINT) AS VARCHAR) AS numero_de_cliente
                    FROM _ids WHERE NOT ({bad_where})
                    QUALIFY row_number() OVER (PARTITION BY _mes, CAST(_id_dec AS BIGINT) ORDER BY _fila) = 1""")
    before = dict(con.execute(f'SELECT _mes, count(*) FROM _ids WHERE NOT ({bad_where}) GROUP BY 1').fetchall())
    after = dict(con.execute(f'SELECT TRY_CAST(foto_mes AS INTEGER), count(*) FROM {dest} GROUP BY 1').fetchall())
    for m in sorted(before):
        if after.get(m, 0) < before[m]:
            ctx.alert('grave', 'clientes_repetidos', f'{m}: {before[m] - after.get(m, 0):,} filas con cliente '
                      f'repetido; se queda la primera de cada cliente')
    con.execute('DROP TABLE _ids')
    return after
