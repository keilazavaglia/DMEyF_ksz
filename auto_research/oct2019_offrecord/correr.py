"""EXPLORATORIO, off the record (pedido de KSZ, 07/12): ganancia de S1, S2 y S3 del pipeline en octubre 2019.

Octubre 2019 es el mes reservado: esto NO decide nada, solo muestra cómo da. Usa el código del pipeline tal cual
(mismas estrategias, semillas y corte 4.100) sobre una COPIA del almacén, para no tocar el de clase:
    C:/Users/keila/datos/pipeline_0/store_oct2019_offrecord
  S1: reentrena con m-5..m-2 = 201905-201908, 10 semillas
  S2: el modelo congelado (201906-201909), ya guardado
  S3: la sombra, con su propia ventana
Predice 201910 como un backtest y lo mide con la clase completa (201910 ya tiene BAJA+2 con 201912).

Uso (desde py/pipeline):
    $env:PIPELINE_STORE_DIR = 'C:/Users/keila/datos/pipeline_0/store_oct2019_offrecord'
    ..\\.venv\\Scripts\\python.exe ..\\auto_research\\oct2019_offrecord\\correr.py
"""
import json
import os
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PIPE = AQUI.parent.parent / 'pipeline'
sys.path.insert(0, str(PIPE))
os.chdir(PIPE)

from config import Context, load_settings          # noqa: E402
from evaluation.real import measure                # noqa: E402
from storage import Database, Store                # noqa: E402
from strategies import get_strategy                # noqa: E402
from strategies.runner import run_prediction       # noqa: E402

OCT = 201910


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    settings = load_settings('config/pc_ksz.json')
    assert 'offrecord' in str(settings.store_path), f'No es la copia del almacén: {settings.store_path}'
    store = Store(settings.store_path)
    db = Database(store.db_path)
    ctx = Context(settings=settings, store=store, db=db, month=OCT, run_id=None)
    for name in settings.strategies:
        t = time.perf_counter()
        o = run_prediction(ctx, get_strategy(name, ctx), OCT, elegida=name == settings.champion, backtest=True,
                           deadline=None)
        print(f'{o.message} ({time.perf_counter() - t:,.0f} s)', flush=True)
    print(measure(ctx).message, flush=True)
    rows = db.query('SELECT strategy, auc, profit, n_sent, baja2_sent, baja2_total, n_best, profit_best '
                    'FROM real_metrics WHERE month=? ORDER BY strategy', (OCT,))
    res = {r[0]: dict(zip(['auc', 'ganancia_4100', 'n_enviados', 'baja2_atrapadas', 'baja2_total', 'n_optimo',
                           'ganancia_optima'], r[1:])) for r in rows}
    for k, v in res.items():
        print(k, v, flush=True)
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1, default=float), encoding='utf-8')


if __name__ == '__main__':
    main()
