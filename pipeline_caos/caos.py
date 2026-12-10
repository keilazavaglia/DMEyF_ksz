"""Prueba de caos: julio 2020 con UNA falla por caso, en una copia aislada del almacén (plan en plan.md).

    python pipeline_caos/caos.py preparar          copia el almacén real a caos/base y le saca julio (una vez)
    python pipeline_caos/caos.py correr [casos]    corre los casos (por defecto todos, en orden) -> resultados.jsonl
    python pipeline_caos/caos.py informe           tabla RESULTADOS.md a partir de resultados.jsonl

Idea, con un ejemplo: el caso 34 toma el julio sano, cambia en mcaja_ahorro "1234.56" por "1234,56", lo deja en
caos/input/202007.csv, restaura caos/trabajo al estado de junio y corre `main.py run` apuntando a la copia. Después
lee la base de la copia (estado de la corrida, alertas) y compara la lista de 4.100 con la del control.
El pipeline real (py/pipeline_0/store, input, output y el almacén de C:/Users/keila/datos/pipeline_0/store) solo se LEE.
"""
import gzip
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
PIPE = AQUI.parent / 'pipeline'
PY = AQUI.parent / '.venv' / 'Scripts' / 'python.exe'
REAL = Path('C:/Users/keila/datos/pipeline_0/store')             # almacén real: solo lectura
JULIO = Path('C:/Users/keila/datos/pipeline_0/entradas/202007.csv')
JUNIO = Path('C:/Users/keila/datos/pipeline_0/entradas/202006.csv')
SALIDA_REAL = PIPE / 'output' / 'churn_202007.csv'              # lista real de julio (procesada por KSZ el 07/12)
CAOS = Path('C:/Users/keila/datos/pipeline_0/caos')
BASE, TRABAJO = CAOS / 'base', CAOS / 'trabajo'
INPUT, OUTPUT = CAOS / 'input', CAOS / 'output'
MANIFIESTO = CAOS / 'manifiesto_base.json'
RESULTADOS = AQUI / os.environ.get('CAOS_RESULTADOS', 'resultados.jsonl')   # otro archivo para repetir casos
M = 202007
N_SEND = 4100


# ------------------------------------------------------------------------------------------------
# Preparar la copia (una sola vez)
def preparar():
    if BASE.exists():
        sys.exit(f'{BASE} ya existe: borrarlo a mano si se quiere rehacer')
    t = time.perf_counter()
    shutil.copytree(REAL, BASE)                      # copy2: conserva fechas (las usa la restauración)
    # Sacarle julio a la copia: archivos de 202007 y lo que la corrida de julio escribió en la base
    for p in list(BASE.rglob(f'{M}.*')):
        p.unlink()
    for p in (BASE / 'cuarentena').glob('*') if (BASE / 'cuarentena').exists() else []:
        if p.stem == str(M):
            p.unlink()
    con = sqlite3.connect(BASE / 'pipeline.sqlite')
    run_ids = [r[0] for r in con.execute('SELECT run_id FROM runs WHERE month = ?', (M,))]
    q = ','.join('?' * len(run_ids)) or 'NULL'
    con.execute(f'DELETE FROM steps WHERE run_id IN ({q})', run_ids)
    con.execute(f'DELETE FROM alerts WHERE run_id IN ({q}) OR month = ?', run_ids + [M])
    con.execute(f'DELETE FROM runs WHERE run_id IN ({q})', run_ids)
    con.execute(f'DELETE FROM real_metrics WHERE measured_in_run IN ({q})', run_ids)
    for tabla in ('files', 'column_profile', 'predictions', 'importance', 'profit_curves', 'real_metrics'):
        con.execute(f'DELETE FROM {tabla} WHERE month = ?', (M,))
    con.commit()
    con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    con.close()
    # clases.parquet de la copia trae las clases calculadas con julio: cada corrida las recalcula desde el crudo,
    # así que no importa (se deja como está).
    shutil.copytree(BASE, TRABAJO)
    manifiesto = {str(p.relative_to(BASE)): [p.stat().st_size, p.stat().st_mtime_ns]
                  for p in BASE.rglob('*') if p.is_file()}
    MANIFIESTO.write_text(json.dumps(manifiesto), encoding='utf-8')
    print(f'Copia lista en {time.perf_counter() - t:,.0f} s; corridas de julio sacadas: {run_ids}; '
          f'{len(manifiesto):,} archivos')


def restaurar():
    """Deja caos/trabajo igual a caos/base: borra lo que no está en base y recopia lo que cambió."""
    manifiesto = json.loads(MANIFIESTO.read_text(encoding='utf-8'))
    for p in list(TRABAJO.rglob('*')):
        if p.is_file() and str(p.relative_to(TRABAJO)) not in manifiesto:
            p.unlink()
    for rel, (size, mtime) in manifiesto.items():
        p = TRABAJO / rel
        if not p.exists() or p.stat().st_size != size or p.stat().st_mtime_ns != mtime:
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(BASE / rel, p)
    for d in (INPUT, OUTPUT):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)


# ------------------------------------------------------------------------------------------------
# Armado de cada archivo defectuoso. El julio sano se lee como texto: encabezado + filas (listas de valores).
def leer_julio():
    lineas = JULIO.read_text(encoding='utf-8').splitlines()
    return lineas[0].split(','), [l.split(',') for l in lineas[1:]]


def escribir(path, header, filas, sep=','):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(sep.join(header) + '\n')
        for r in filas:
            f.write(sep.join(r) + '\n')


def top20():
    con = sqlite3.connect(f'file:{(BASE / "pipeline.sqlite").as_posix()}?mode=ro', uri=True)
    rows = con.execute("SELECT variable FROM importance WHERE strategy='s1_principal' AND month="
                       "(SELECT max(month) FROM importance WHERE strategy='s1_principal') ORDER BY gain DESC").fetchall()
    out = []
    for (v,) in rows:
        base = v.rsplit('_', 1)[0] if v.rsplit('_', 1)[-1] in ('lag1', 'lag2', 'delta1', 'delta2') else v
        if base not in out:
            out.append(base)
    return out[:20]


def cambiar_columna(header, filas, col, f):
    i = header.index(col)
    for r in filas:
        r[i] = f(r[i])


def num(x):
    try:
        return float(x)
    except ValueError:
        return None


def armar(caso, destino: Path):
    """Escribe el archivo del caso en destino (input/202007.csv salvo excepciones). Devuelve una nota."""
    rnd = random.Random(int(caso.lstrip('C').rstrip('ab') or 0) + 1000)
    src = JULIO
    if caso in ('66', '66b'):                            # extra (pregunta del 08/12): sin referencia de calidad
        (TRABAJO / 'referencia' / 'calidad.json').unlink()
        if caso == '66':
            shutil.copy2(src, destino)
            return 'julio sano, sin store/referencia/calidad.json'
        caso = '48'                                      # + ctrx_quarter vacía: ¿se detecta la rotura sin referencia?
    if caso in ('C0a', 'C0b', '23', '64x'):
        shutil.copy2(src, destino)
        return 'julio sano'
    if caso == '3':
        destino.write_bytes(b'\xef\xbb\xbf' + src.read_bytes())
        return 'BOM UTF-8 al inicio'
    if caso == '10':
        b = src.read_bytes()
        corte = len(b) // 2
        while b[corte:corte + 1] in (b'\n', b','):      # que corte en medio de un valor
            corte += 1
        destino.write_bytes(b[:corte])
        return f'cortado en el byte {corte:,} de {len(b):,}'
    if caso == '18':
        with open(src, 'rb') as fi, gzip.open(destino.with_name('202007.csv.gz'), 'wb') as fo:
            shutil.copyfileobj(fi, fo)
        return 'input/202007.csv.gz'
    if caso == '20':
        shutil.copy2(JUNIO, destino)
        return 'contenido de 202006.csv con nombre 202007.csv'

    header, filas = leer_julio()
    nota = ''
    if caso == '1':
        escribir(destino, header, filas, sep=';')
        return 'separador ;'
    if caso == '5':
        with open(destino, 'w', encoding='utf-8', newline='\n') as f:
            for r in filas:
                f.write(','.join(r) + '\n')
        return 'sin encabezado'
    if caso == '9':
        k = len(filas) // 2
        filas[k] = filas[k] + ['999']
        nota = f'fila {k + 2} con un campo de más'
    elif caso == '11':
        filas = filas[:len(filas) // 2]
        nota = f'{len(filas):,} filas de {len(filas) * 2:,}'
    elif caso == '24':
        i = header.index('ctrx_quarter')
        header = header[:i] + header[i + 1:]
        filas = [r[:i] + r[i + 1:] for r in filas]
        nota = 'sin ctrx_quarter'
    elif caso == '28':
        header = header + ['clase_ternaria']
        for r in filas:
            u = rnd.random()
            r.append('BAJA+2' if u < 0.006 else 'BAJA+1' if u < 0.012 else 'CONTINUA')
        nota = 'clase_ternaria sintética (0,6 % BAJA+2, 0,6 % BAJA+1)'
    elif caso == '32':
        filas = [r[:2] + [''] + r[2:-1] for r in filas]
        nota = 'desde la 3.ª columna, los valores corridos un lugar a la derecha (la última se pierde)'
    elif caso == '33':
        a, b = header.index('mcaja_ahorro'), header.index('mcuenta_corriente')
        for r in filas:
            r[a], r[b] = r[b], r[a]
        nota = 'mcaja_ahorro <-> mcuenta_corriente'
    elif caso == '34':
        cambiar_columna(header, filas, 'mcaja_ahorro', lambda x: f'"{x.replace(".", ",")}"' if '.' in x else x)
        n = sum('"' in r[header.index('mcaja_ahorro')] for r in filas)
        nota = f'mcaja_ahorro con coma decimal entre comillas en {n:,} filas'
    elif caso == '37':
        enteros = 0
        for i, c in enumerate(header):
            if c in ('numero_de_cliente', 'foto_mes'):
                continue
            for r in filas:
                if r[i] and '.' not in r[i] and 'e' not in r[i].lower():
                    r[i] += '.0'
                    enteros += 1
        nota = f'{enteros:,} valores enteros escritos con .0'
    elif caso == '41':
        for col in ('ctrx_quarter', 'mcaja_ahorro'):
            cambiar_columna(header, filas, col, lambda x: rnd.choice(['#N/A', '-', '#¡VALOR!']) if rnd.random() < 0.05 else x)
        nota = '5 % de ctrx_quarter y mcaja_ahorro con #N/A, - o #¡VALOR!'
    elif caso == '43':
        cambiar_columna(header, filas, 'mcaja_ahorro', lambda x: rnd.choice(['Inf', '-Inf']) if rnd.random() < 0.01 else x)
        nota = '1 % de mcaja_ahorro con Inf o -Inf'
    elif caso == '44':
        money = json.loads((BASE / 'historia' / 'esquema.json').read_text(encoding='utf-8'))['money']
        for col in money:
            cambiar_columna(header, filas, col, lambda x: repr(num(x) / 1000) if num(x) is not None else x)
        nota = f'{len(money)} montos divididos por 1.000'
    elif caso == '46':
        cambiar_columna(header, filas, 'Visa_status', lambda x: repr(num(x) + 1) if num(x) is not None else x)
        nota = 'Visa_status + 1'
    elif caso == '48':
        cambiar_columna(header, filas, 'ctrx_quarter', lambda x: '')
        nota = 'ctrx_quarter vacía en todas las filas'
    elif caso == '49':
        cols = top20()
        idx = [header.index(c) for c in cols if c in header]
        for r in filas:
            for i in idx:
                if rnd.random() < 0.30:
                    r[i] = ''
        nota = '30 % de vacíos en: ' + ', '.join(cols)
    elif caso == '51':
        n = 0
        for r in filas:
            if rnd.random() < 0.10:
                r[0] = f'{float(r[0]):.5E}'                 # 6 cifras significativas, como Excel: 4.81234E+07
                n += 1
        nota = f'{n:,} ids en notación científica de 6 cifras'
    elif caso == '53':
        dup = rnd.sample(range(len(filas)), 500)
        for k in dup:
            filas.insert(rnd.randrange(len(filas)), list(filas[k]))
        nota = '500 filas repetidas en posiciones al azar'
    elif caso == '57':
        for r in filas:
            r[0] = str(int(float(r[0])) + 1_000_000_000)
        nota = 'id + 1.000.000.000 en todas las filas'
    elif caso == '59':
        cambiar_columna(header, filas, 'foto_mes', lambda x: '202006')
        nota = 'foto_mes = 202006'
    elif caso == '60':                                   # extra (pregunta de KSZ del 08/12)
        cambiar_columna(header, filas, 'foto_mes', lambda x: '202007.0')
        nota = 'foto_mes = 202007.0'
    elif caso == '61':                                   # extra (pregunta de KSZ del 08/12)
        cambiar_columna(header, filas, 'foto_mes', lambda x: '2020-07')
        nota = 'foto_mes = 2020-07'
    elif caso == '63':
        n = 0
        for r in filas:
            if rnd.random() < 0.05:
                r[1] = ''
                n += 1
        nota = f'foto_mes vacío en {n:,} filas'
    elif caso == '64':
        orig = [list(r) for r in filas]
        for k in range(1, 10):
            for r in orig:
                filas.append([str(int(float(r[0])) + k * 1_000_000_000)] + r[1:])
        nota = f'{len(filas):,} filas (julio + 9 copias con ids nuevos)'
    else:
        raise ValueError(caso)
    escribir(destino, header, filas)
    return nota


# ------------------------------------------------------------------------------------------------
CASOS = ['C0a', 'C0b', '1', '3', '5', '9', '10', '11', '18', '20', '23', '24', '28', '32', '33', '34', '37', '41',
         '43', '44', '46', '48', '49', '51', '53', '57', '59', '60', '61', '63', '64', '66', '66b']
REENTRENA = {'C0b', '11', '51', '57', '63'}         # cambian la población de julio -> clases de mayo -> S1 reentrena


def env():
    e = dict(os.environ)
    e.update({'PIPELINE_STORE_DIR': str(TRABAJO), 'PIPELINE_INPUT_DIR': str(INPUT),
              'PIPELINE_OUTPUT_DIR': str(OUTPUT), 'PYTHONIOENCODING': 'utf-8'})
    return e


def lanzar(args, matar_en_paso=None, timeout=3600):
    """Corre main.py con la copia. Si matar_en_paso, mata el proceso cuando ese paso empieza (caso 23)."""
    cmd = [str(PY), 'main.py', *args, '--sin-dashboard']
    t = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=PIPE, env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding='utf-8', errors='replace')
    if matar_en_paso:
        while p.poll() is None:
            time.sleep(2)
            try:
                con = sqlite3.connect(f'file:{(TRABAJO / "pipeline.sqlite").as_posix()}?mode=ro', uri=True)
                r = con.execute("SELECT 1 FROM steps WHERE step=? AND status='en_curso'", (matar_en_paso,)).fetchone()
                con.close()
            except sqlite3.Error:
                r = None
            if r:
                time.sleep(5)
                p.kill()
                break
    out, _ = p.communicate(timeout=timeout)
    return p.returncode, out, time.perf_counter() - t


def lista(path):
    if not path.exists():
        return None
    return pd.read_csv(path)


def leer_corrida():
    con = sqlite3.connect(f'file:{(TRABAJO / "pipeline.sqlite").as_posix()}?mode=ro', uri=True)
    runs = con.execute('SELECT run_id, status, seconds, message FROM runs WHERE run_id > '
                       '(SELECT coalesce(max(run_id), 0) FROM runs WHERE month < ? OR month IS NULL) ORDER BY run_id',
                       (M,)).fetchall()
    ids = [r[0] for r in runs]
    q = ','.join('?' * len(ids)) or 'NULL'
    alerts = con.execute(f'SELECT run_id, level, check_name, message FROM alerts WHERE run_id IN ({q}) '
                         f'ORDER BY alert_id', ids).fetchall()
    steps = con.execute(f'SELECT run_id, step, status, round(seconds, 1), message FROM steps WHERE run_id IN ({q}) '
                        f'ORDER BY run_id, position', ids).fetchall()
    may = con.execute("SELECT strategy, profit, baja2_total, auc FROM real_metrics WHERE month = 202005 AND backtest = 0"
                      ).fetchall()
    preds = con.execute('SELECT strategy, n_clients, n_seeds, fallback FROM predictions WHERE month = ?', (M,)).fetchall()
    con.close()
    return {'runs': runs, 'alerts': alerts, 'steps': steps, 'mayo': may, 'predicciones': preds}


def validar(df):
    if df is None:
        return 'sin salida'
    probs = []
    if int(df.enviar.sum()) != N_SEND:
        probs.append(f'enviar = 1 en {int(df.enviar.sum())}')
    if df.numero_de_cliente.duplicated().any():
        probs.append('ids repetidos')
    if df.numero_de_cliente.dtype.kind not in 'iu':
        probs.append(f'ids de tipo {df.numero_de_cliente.dtype}')
    return 'OK' if not probs else '; '.join(probs)


def coincidencia(df, ref):
    if df is None or ref is None:
        return None
    a = set(df.loc[df.enviar == 1, 'numero_de_cliente'])
    b = set(ref.loc[ref.enviar == 1, 'numero_de_cliente'])
    return round(100 * len(a & b) / len(b), 2)


def correr(casos):
    ref = lista(SALIDA_REAL)
    hechos = set()
    if RESULTADOS.exists():
        hechos = {json.loads(l)['caso'] for l in RESULTADOS.read_text(encoding='utf-8').splitlines() if l.strip()}
    for caso in casos:
        if caso in hechos:
            print(f'{caso}: ya está en resultados.jsonl, se saltea', flush=True)
            continue
        t0 = time.perf_counter()
        restaurar()
        if caso in REENTRENA:
            for d in (TRABAJO / 'modelos' / 'r4m').glob('202002_202005_*'):
                shutil.rmtree(d)
        destino = INPUT / f'{M}.csv'
        nota = armar(caso, destino)
        t_armado = time.perf_counter() - t0
        salida = []
        if caso == '18':
            codigo, out, seg = lanzar(['run'])                         # descubre solo lo que hay en input/
            salida.append(out)
        elif caso == '23':
            codigo, out, seg1 = lanzar(['run', str(destino)], matar_en_paso='variables_del_mes')
            salida.append(f'--- primera corrida (cortada), código {codigo}\n{out}')
            codigo, out, seg = lanzar(['run', str(destino)])
            salida.append(f'--- relanzada\n{out}')
            seg += seg1
        else:
            codigo, out, seg = lanzar(['run', str(destino)])
            salida.append(out)
        df = lista(OUTPUT / f'churn_{M}.csv')
        if df is not None:                                # se guarda la lista del caso (para medir ganancia después)
            (CAOS / 'listas').mkdir(exist_ok=True)
            shutil.copy2(OUTPUT / f'churn_{M}.csv', CAOS / 'listas' / f'{caso}.csv')
        r = {'caso': caso, 'nota': nota, 'codigo_salida': codigo, 'segundos': round(seg, 1),
             'armado_segundos': round(t_armado, 1), 'reentrena': caso in REENTRENA,
             'salida': validar(df), 'clientes_salida': None if df is None else len(df),
             'coincide_con_real_pct': coincidencia(df, ref),
             'escribio': None if df is None else sorted(df.estrategia.unique().tolist()),
             **leer_corrida(), 'log_cola': '\n'.join(salida)[-3000:]}
        with open(RESULTADOS, 'a', encoding='utf-8') as f:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + '\n')
        print(f'{caso}: {r["salida"]}, coincide {r["coincide_con_real_pct"]} %, estado '
              f'{[x[1] for x in r["runs"]]}, {seg / 60:,.1f} min', flush=True)
        for p in INPUT.glob('*'):
            p.unlink()


def informe():
    filas = [json.loads(l) for l in RESULTADOS.read_text(encoding='utf-8').splitlines() if l.strip()]
    lines = ['| Caso | Falla | Estado | Salida | % lista = real | Alertas (gravedad: chequeo) | min |', '|---|---|---|---|---|---|---|']
    for r in filas:
        al = '; '.join(f'{a[1]}: {a[2]}' for a in r['alerts'] if a[2] not in ('drift_psi',)) or '—'
        estado = ', '.join(x[1] for x in r['runs']) or 'sin corrida'
        lines.append(f"| {r['caso']} | {r['nota']} | {estado} | {r['salida']} | {r['coincide_con_real_pct']} | {al} | "
                     f"{r['segundos'] / 60:,.1f} |")
    (AQUI / 'tabla_cruda.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    accion = sys.argv[1] if len(sys.argv) > 1 else ''
    if accion == 'preparar':
        preparar()
    elif accion == 'correr':
        correr(sys.argv[2:] or CASOS)
    elif accion == 'informe':
        informe()
    else:
        print(__doc__)
