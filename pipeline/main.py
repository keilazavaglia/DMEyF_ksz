"""Punto de entrada único del pipeline.

    python main.py setup                                              deja el almacén listo (una sola vez)
    python main.py run [input/<yyyymm>.csv] [--force]                 procesa los meses nuevos de input/
                                                                      (201901–201912 solo se cargan)
    python main.py train                                              con 2019 cargado: S2 y backtest (una vez)
    python main.py dashboard                                          abre el reporte
    python main.py dag [flujo]                                        muestra los pasos de un flujo

main.py solo traduce el comando a un flujo del orquestador: arma la configuración, el almacenamiento y la base,
abre el dashboard y le pasa el control a orchestrator.run_flow. `run` sin archivo procesa, en orden de mes,
todos los archivos de input/ que todavía no se procesaron (cada uno en su propia corrida).
"""
import argparse
import sys
from pathlib import Path

import orchestrator
from config import Context, load_settings, log, setup_logging
from dashboard.launcher import ensure_running
from ingestion import month_from_name, new_files
from storage import Database, Store


def build_parser():
    p = argparse.ArgumentParser(description='Pipeline de churn (competencia 2). Ver README.md.')
    p.add_argument('--config', help='archivo JSON que pisa campos de config/settings.py')
    sub = p.add_subparsers(dest='command', required=True)

    sub.add_parser('setup', help='deja el almacén listo (esquema congelado de 2019); los meses entran con run')

    t = sub.add_parser('train', help='con 201901–201912 cargados: PSI, modelo congelado de S2 y backtest')
    t.add_argument('--sin-dashboard', action='store_true')

    r = sub.add_parser('run', help='procesa los meses nuevos de input/')
    r.add_argument('archivo', nargs='?', help='input/<yyyymm>.csv; si falta, todos los archivos nuevos de input/')
    r.add_argument('--force', action='store_true', help='reprocesar un archivo o mes ya procesado')
    r.add_argument('--sin-dashboard', action='store_true', help='no abrir el navegador')

    sub.add_parser('dashboard', help='abre el reporte en el navegador')

    d = sub.add_parser('dag', help='muestra los pasos de un flujo')
    d.add_argument('flujo', nargs='?', choices=orchestrator.FLOW_NAMES, default=None)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    settings = load_settings(args.config)
    store = Store(settings.store_path)
    setup_logging(store.log_dir)
    db = Database(store.db_path)
    ctx = lambda **kw: Context(settings=settings, store=store, db=db, **kw)

    if args.command == 'dag':
        for flow in [args.flujo] if args.flujo else orchestrator.FLOW_NAMES:
            print(orchestrator.describe(flow, ctx()))
        return 0
    if args.command == 'dashboard':
        print(ensure_running(settings, store))
        return 0

    log.info(f'Máquina: {settings.n_threads} hilos, memoria de DuckDB limitada a {settings.duckdb_memory_limit}'
             + (' — PRUEBA RÁPIDA' if settings.quick_test else ''))
    if args.command == 'setup':
        return 0 if orchestrator.run_flow('setup', ctx()) == 'ok' else 1
    if args.command == 'train':
        if not args.sin_dashboard:
            ensure_running(settings, store)
        return 0 if orchestrator.run_flow('train', ctx()) == 'ok' else 1

    # run
    if args.archivo:
        files = [Path(args.archivo).resolve()]
    else:
        files = new_files(settings.input_path, db)
        if not files:
            print(f'No hay archivos nuevos en {settings.input_path}')
            return 0
    if not args.sin_dashboard:
        ensure_running(settings, store)
    for path in files:
        month = month_from_name(path)
        status = orchestrator.run_flow('run', ctx(month=month, args={'input_file': str(path), 'force': args.force}))
        if status != 'ok':
            log.error(f'{path.name}: corrida {status}; no se procesan los archivos siguientes')
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
