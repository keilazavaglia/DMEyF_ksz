r"""Ensayo 202001–202006 del pipeline nuevo, en serie y sin supervisión (10/12/2026).

Uso (desde la carpeta pipeline):  ..\.venv\Scripts\python.exe tools\ensayo_2020.py
Log: C:\\Users\\keila\\datos\\pipeline\\ensayo_2020.log

1. Espera a que termine el train en curso (si no hay ninguno terminado ni en curso, lo corre).
2. Procesa 202001 y controla que dé razonable contra pipeline_0: ganancia real de 201911 (backtest) de S1 y S2 al
   3,1 % a menos de 20 M de la de pipeline_0 (385,5 M las dos). Si no, frena y lo deja escrito.
3. Si 202001 da bien, sigue con 202002 a 202006, de a uno. Frena ante el primer mes que falle.
"""
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
CONFIG = ['--config', 'config/pc_ksz.json']
DB = 'C:/Users/keila/datos/pipeline/store/pipeline.sqlite'
REF_INPUT = ROOT.parent / 'pipeline_0' / 'input'
PIPELOG = Path('C:/Users/keila/datos/pipeline/store/logs/pipeline.log')
LOG = Path('C:/Users/keila/datos/pipeline/ensayo_2020.log')
REF_201911 = {'s1_principal': 385.5, 's2_congelada': 385.5}   # pipeline_0, ganancia real al 3,1 % (millones)
TOLERANCIA = 20.0


def log(msg):
    line = f'{datetime.now():%Y-%m-%d %H:%M:%S} {msg}'
    print(line, flush=True)
    with LOG.open('a', encoding='utf-8') as f:
        f.write(line + '\n')


def query(sql, params=()):
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def run(args):
    t = time.time()
    r = subprocess.run([PY, 'main.py', *CONFIG, *args], cwd=ROOT)
    log(f'main.py {" ".join(args)} → código {r.returncode} en {(time.time() - t) / 60:.1f} min')
    return r.returncode


def esperar_train():
    while True:
        st = query("SELECT status FROM runs WHERE flow='train' ORDER BY run_id DESC LIMIT 1")
        if st and st[0][0] == 'ok':
            log('train terminado ok')
            return True
        quieto = time.time() - PIPELOG.stat().st_mtime if PIPELOG.exists() else 0
        if st and st[0][0] == 'en_curso' and quieto < 900:      # si el log no se mueve en 15 min, se cortó
            time.sleep(30)
            continue
        log(f'train sin terminar ({st}); lo corro (sigue desde donde quedó)')
        if run(['train', '--sin-dashboard']) != 0:
            return False


def control_202001():
    ok = True
    for s, ref in REF_201911.items():
        r = query('SELECT profit FROM real_metrics WHERE strategy=? AND month=201911', (s,))
        if not r:
            log(f'CONTROL: no hay ganancia real de 201911 para {s}')
            ok = False
            continue
        v = r[0][0] / 1e6
        bien = abs(v - ref) <= TOLERANCIA
        ok &= bien
        log(f'CONTROL 201911 {s}: {v:.1f} M (pipeline_0 {ref} M) → {"ok" if bien else "FUERA DE RANGO"}')
    return ok


def main():
    log('=== ensayo 202001–202006 ===')
    if not esperar_train():
        log('FRENO: el train falló')
        return 1
    for m in range(202001, 202007):
        dst = ROOT / 'input' / f'{m}.csv'
        if not dst.exists():
            shutil.copy2(REF_INPUT / f'{m}.csv', dst)
        if query("SELECT 1 FROM runs WHERE flow='run' AND month=? AND status='ok'", (m,)):
            log(f'{m} ya procesado')
        elif run(['run', f'input/{m}.csv', '--sin-dashboard']) != 0:
            log(f'FRENO: {m} falló')
            return 1
        if m == 202001 and not control_202001():
            log('FRENO: 202001 no da razonable contra pipeline_0; no sigo')
            return 1
    log('=== ensayo terminado: 202001–202006 procesados ===')
    return 0


if __name__ == '__main__':
    sys.exit(main())
