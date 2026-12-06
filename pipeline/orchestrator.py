"""Orquestador: qué pasos tiene cada flujo, en qué orden, y qué pasa cuando uno falla.

Un flujo es una lista ordenada de pasos (el DAG está dibujado en el README). Cada paso:
  - vive en una carpeta (su "componente": ingestion/, quality/, features/, ...),
  - recibe el contexto de la corrida y devuelve un Outcome (mensaje + si reutilizó algo),
  - es reutilizable: si lo que produce ya está en store/, lo lee en vez de recalcularlo.
    Por eso, si una corrida se corta a la mitad, volver a lanzarla sigue desde donde quedó.

Qué pasa cuando un paso no termina bien:
  - StopRun (un chequeo decide "pinchar", p. ej. faltan meses anteriores): la corrida queda 'detenida', el
    motivo queda como alerta grave en el dashboard y los pasos siguientes no corren.
  - Una estrategia que falla no detiene la corrida. Si es la elegida, la salida la escribe S2 (respaldo); si es
    otra, la salida ya estaba escrita. Queda alerta.
  - Cualquier otra excepción: la corrida queda 'error' con el detalle, y no se sigue.

Cada inicio y fin de paso se escribe en la base (tabla steps): el dashboard lo lee en vivo.

Flujos (adaptados por nosotros, 06/12/2026):
  setup  carga 201901–201912 de una vez desde el archivo crudo (como Jaqui): historia, clases, perfil y rotas, y
         las variables de cada mes guardadas. 201911 queda sin BAJA+2 y 201912 sin clase hasta que entre 2020.
  train  modelo congelado de S2 (201906–201909) y backtest de 201911 y 201912
  run    procesa un mes de 2020 de input/: chequeos, historia, clases, medición de M-2, variables, y predicen S1
         (salida), S2 y S3, todo dentro de los 15 minutos
"""
import time
import traceback
from dataclasses import dataclass
from typing import Callable

import evaluation
import features.steps as fsteps
import ingestion
import quality
from config import Context, Outcome, StopRun, log
from strategies import get_strategy
from strategies import runner


@dataclass
class Step:
    name: str
    component: str          # carpeta donde vive el código del paso
    description: str
    run: Callable[[Context], Outcome]
    optional: bool = False  # si falla, se avisa y se sigue (estrategias: la salida tiene respaldo)


def build_flow(flow: str, ctx: Context) -> list[Step]:
    s = ctx.settings
    if flow == 'setup':
        return [
            Step('preparar_almacen', 'ingestion', 'Copia el esquema congelado de 2019 (columnas, tipos, montos)',
                 ingestion.prepare_store),
            Step('cargar_historia', 'ingestion', 'Carga 201901–201912 del archivo crudo, un parquet por mes; ids '
                 'controlados', ingestion.load_history),
            Step('calcular_clases', 'ingestion', 'Clase de cada cliente y mes por presencia (201911 sin BAJA+2, '
                 '201912 sin clase)', ingestion.update_labels),
            Step('perfilar_historia', 'quality', 'Perfil de cada mes, variables rotas (regla de Jaqui) y referencia '
                 'del PSI (201901–201910)', quality.profile_history),
            Step('variables_historia', 'features', 'Rotas reparadas y variables de 201901–201912 de cada receta; '
                 'quedan guardadas', fsteps.history_features),
        ]
    if flow == 'train':
        # Se corre una vez, después de setup. Sin Optuna: los hiperparámetros están fijos.
        steps = []
        for name in s.strategies:
            for step_name, component, description, fn in get_strategy(name, ctx).offline_steps():
                steps.append(Step(step_name, component, description, fn))
        steps.append(Step('backtest_2019', 'strategies',
                          'Predice 201911 y 201912 como si el pipeline ya funcionara (ganancia real desde 202001)',
                          runner.backtest_step))
        return steps
    if flow == 'run':
        load = [
            Step('leer_archivo', 'ingestion', 'Nombre, ya procesado, meses anteriores, un solo mes, ids, repetidos',
                 ingestion.read_file),
            Step('chequear_columnas', 'quality', 'Columnas faltantes o sobrantes, valores no numéricos',
                 quality.check_columns),
            Step('chequear_contenido', 'quality', 'Perfil, variables rotas, faltantes inesperados, PSI contra 2019',
                 quality.check_content),
            Step('agregar_a_historia', 'ingestion', 'Guarda el mes en la historia', ingestion.append_month),
            Step('calcular_clases', 'ingestion', 'Recalcula las clases: el mes M-2 queda completo',
                 ingestion.update_labels),
            Step('medir_meses_con_clase', 'evaluation', 'Ganancia y AUC reales de lo que se predijo para M-2',
                 evaluation.measure),
            Step('variables_del_mes', 'features', 'Rotas reparadas y variables del mes nuevo; quedan guardadas',
                 fsteps.month_features),
        ]
        close = Step('cerrar_mes', 'evaluation', 'Registra el archivo como procesado y controla los 15 minutos',
                     evaluation.close_month)
        others = [n for n in s.strategies if n != s.champion]
        return [
            *load,
            Step(f'estrategia_{s.champion}', 'strategies',
                 f'Elegida: entrena sus semillas controlando el reloj y predice ({s.champion})',
                 runner.predict_step(s.champion, elegida=True), optional=True),
            Step('escribir_salida', 'strategies',
                 'output/churn_<mes>.csv con la elegida (o con S2 si la elegida falló); se controla el formato',
                 runner.write_output),
            *[Step(f'estrategia_{n}', 'strategies', f'Después de la salida, para comparar: predice ({n})',
                   runner.predict_step(n, elegida=False), optional=True) for n in others],
            close,
        ]
    raise ValueError(f'Flujo desconocido: {flow}')


FLOW_NAMES = ['setup', 'train', 'run']


def describe(flow: str, ctx: Context) -> str:
    lines = [f'Flujo "{flow}":']
    for i, st in enumerate(build_flow(flow, ctx), 1):
        lines.append(f'  {i:>2}. {st.name:<28} [{st.component}/]  {st.description}')
    return '\n'.join(lines)


def run_flow(flow: str, ctx: Context) -> str:
    """Corre los pasos del flujo en orden. Devuelve el estado final: ok | detenida | error."""
    steps = build_flow(flow, ctx)
    db = ctx.db
    ctx.state['started'] = time.time()
    ctx.state['deadline'] = ctx.state['started'] + ctx.settings.time_limit_minutes * 60 \
        - ctx.settings.time_reserve_seconds if flow == 'run' else None
    ctx.run_id = db.start_run(flow, ctx.month)
    db.plan_steps(ctx.run_id, steps)
    log.info(f'Corrida {ctx.run_id}: flujo "{flow}"' + (f', mes {ctx.month}' if ctx.month else ''))
    start = time.perf_counter()
    status, message = 'ok', None
    for step in steps:
        db.step_started(ctx.run_id, step.name)
        ctx.state['current_step'] = step.name
        t0 = time.perf_counter()
        try:
            outcome = step.run(ctx) or Outcome()
        except StopRun as e:
            seconds = time.perf_counter() - t0
            db.step_ended(ctx.run_id, step.name, 'detenido', seconds, str(e))
            ctx.alert('grave', step.name, f'Corrida detenida: {e}')
            log.error(f'[{step.name}] corrida detenida: {e}')
            status, message = 'detenida', str(e)
            break
        except Exception as e:
            seconds = time.perf_counter() - t0
            detail = f'{type(e).__name__}: {e}'
            db.step_ended(ctx.run_id, step.name, 'error', seconds, detail)
            log.error(f'[{step.name}] error:\n{traceback.format_exc()}')
            if step.optional:
                ctx.alert('grave' if step.name == f'estrategia_{ctx.settings.champion}' else 'aviso', step.name,
                          f'Falló la estrategia (la salida tiene respaldo): {detail}')
                continue
            ctx.alert('grave', step.name, f'Error inesperado: {detail}')
            status, message = 'error', detail
            break
        seconds = time.perf_counter() - t0
        db.step_ended(ctx.run_id, step.name, 'reutilizado' if outcome.reused else 'ok', seconds, outcome.message)
        log.info(f'[{step.name}] {seconds:,.1f} s — {outcome.message}')
    total = time.perf_counter() - start
    db.end_run(ctx.run_id, status, total, message)
    log.info(f'Corrida {ctx.run_id} terminada: {status} en {total:,.1f} s')
    con = ctx.state.pop('con', None)
    if con is not None:
        con.close()
    return status
