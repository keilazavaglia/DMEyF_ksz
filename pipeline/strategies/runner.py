"""Correr una estrategia sobre un mes: modelos -> scores -> enviar -> guardar. Y escribir la salida.

Orden de cada mes (el reloj de 15 min corre desde que se lanza hasta que están la salida y el reporte):
  1. la elegida (S1) entrena sus 10 semillas, controlando el reloj antes de cada una, y predice
  2. se escribe output/churn_<m>.csv con la elegida; si la elegida falló o no tiene predicción, con S2 (respaldo,
     no entrena: predice en segundos). Se relee y se controla el formato.
  3. las demás estrategias (S2, S3) predicen después, para comparar en el tablero.

Lo que queda guardado de cada predicción:
  store/scores/<estrategia>/<m>.parquet    numero_de_cliente, score, enviar (para medir la ganancia real en m+2)
  tabla predictions                        cuántos se contactan, semillas, meses de entrenamiento, tiempos
  tabla importance                         importancia de variables (ganancia promedio de las semillas)

Si las predicciones del mes ya están guardadas (una corrida anterior que se cortó después), se reutilizan.

Adaptado del pipeline de Jaqui. Cambios nuestros: corte = N fijo (settings.n_send) en vez de un porcentaje;
la salida se controla después de escribirla; el respaldo es S2 congelada.
"""
import time

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from config import Outcome, StopRun, log
from evaluation.metrics import send_flags
from storage import commit, now, tmp_path

from . import get_strategy

BACKUP = 's2_congelada'   # respaldo: no entrena en producción, predice en segundos


def run_prediction(ctx, strategy, month: int, elegida: bool, backtest: bool, deadline: float | None):
    store, db, s = ctx.store, ctx.db, ctx.settings
    path = store.scores_path(strategy.name, month)
    if path.exists() and db.query('SELECT 1 FROM predictions WHERE strategy=? AND month=?', (strategy.name, month)):
        return Outcome(f'{strategy.name}: predicciones de {month} ya guardadas; se reutilizan.', reused=True)

    months = strategy.train_months(month)
    # Una estrategia que no reentrena (S2) nunca entrena en producción: usa las semillas que dejó el train.
    ms = strategy.models_for(months, deadline, allow_train=strategy.retrains)
    fallback = None
    if not ms.boosters:
        # Sin tiempo para ninguna semilla: se usa el modelo congelado (S2, entrenado offline con 201906–201909).
        static = get_strategy(BACKUP, ctx)
        ms = static.models_for(static.train_months(month), None, allow_train=False)
        if not ms.boosters:
            # RuntimeError y no StopRun: en un paso opcional (S2, S3) el orquestador avisa y sigue; StopRun
            # detendría el mes entero aunque la salida ya esté escrita.
            raise RuntimeError(f'{strategy.name}: no hay modelos para predecir {month} y no hay modelo congelado '
                               f'guardado (¿falta correr `main.py train`?)')
        fallback = f'modelo congelado {ms.months[0]}–{ms.months[-1]}'
        ctx.alert('grave', 'tiempo', f'{strategy.name}: sin tiempo para entrenar; predijo con el {fallback}')
    elif len(ms.boosters) < len(strategy.seeds):
        ctx.alert('aviso', 'tiempo', f'{strategy.name}: por tiempo, usó {len(ms.boosters)} de '
                  f'{len(strategy.seeds)} semillas')

    ids, scores, predict_seconds = strategy.score(ms, month)
    sent = send_flags(scores, ids, s.n_send)
    tmp = tmp_path(path)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({'numero_de_cliente': ids, 'score': scores, 'enviar': sent}), tmp)
    commit(tmp, path)

    db.replace_rows('predictions', {'strategy': strategy.name, 'month': month}, [{
        'strategy': strategy.name, 'month': month, 'champion': int(elegida), 'backtest': int(backtest),
        'n_clients': len(ids), 'n_sent': int(sent.sum()), 'share': float(sent.sum()) / len(ids),
        'score_mean': float(scores.mean()), 'n_seeds': len(ms.boosters), 'train_first': ms.months[0],
        'train_last': ms.months[-1], 'train_rows': ms.train_rows, 'train_seconds': ms.train_seconds,
        'predict_seconds': predict_seconds, 'fallback': fallback, 'created_at': now()}])
    gain = np.mean([b.feature_importance(importance_type='gain') for b in ms.boosters], axis=0)
    names = ms.boosters[0].feature_name()
    top = np.argsort(-gain)[:50]
    db.replace_rows('importance', {'strategy': strategy.name, 'month': month}, [
        {'strategy': strategy.name, 'month': month, 'variable': names[j], 'gain': float(gain[j]), 'position': k + 1}
        for k, j in enumerate(top)])
    trained = f'{ms.trained_now} semillas entrenadas en {ms.train_seconds:,.0f} s' if ms.trained_now else \
        'modelos ya guardados'
    return Outcome(f'{strategy.name} predijo {month} con {len(ms.boosters)} semillas '
                   f'(entrenadas con {ms.months[0]}–{ms.months[-1]}; {trained}); contacta {int(sent.sum()):,} '
                   f'de {len(ids):,}; suma de probabilidades {scores.sum():,.0f}.'
                   + (f' Respaldo: {fallback}.' if fallback else ''))


def _check_output(path, expected_ids: np.ndarray, n_send: int) -> list[str]:
    """Relee la salida como texto y controla lo que pide la consigna (cambio nuestro)."""
    problems = []
    out = pd.read_csv(path, dtype=str)
    for col in ('numero_de_cliente', 'probabilidad', 'enviar'):
        if col not in out.columns:
            problems.append(f'falta la columna {col}')
    if problems:
        return problems
    if not out.numero_de_cliente.str.fullmatch(r'\d+').all():
        problems.append('hay numero_de_cliente que no son enteros (¿notación científica?)')
    if out.numero_de_cliente.duplicated().any():
        problems.append('hay clientes repetidos')
    if set(out.numero_de_cliente.astype('int64')) != set(expected_ids.tolist()):
        problems.append('los clientes no son exactamente los del mes')
    if not out.enviar.isin(['0', '1']).all():
        problems.append('enviar tiene valores distintos de 0 y 1')
    elif (out.enviar == '1').sum() != min(n_send, len(out)):
        problems.append(f'enviar = 1 en {(out.enviar == "1").sum()} clientes (se esperaban {n_send})')
    return problems


def write_output(ctx) -> Outcome:
    """output/churn_<m>.csv con la recomendación de la elegida (o de S2 si la elegida no pudo)."""
    m, s = ctx.month, ctx.settings
    source = s.champion
    path = ctx.store.scores_path(source, m)
    if not path.exists() or not ctx.db.query('SELECT 1 FROM predictions WHERE strategy=? AND month=?', (source, m)):
        source = BACKUP
        if source == s.champion:
            raise StopRun(f'La elegida {s.champion} no tiene predicciones para {m}')
        ctx.alert('grave', 'salida', f'La elegida {s.champion} no pudo predecir {m}: la salida la escribe {source} '
                  f'(respaldo)')
        backup = get_strategy(source, ctx)
        o = run_prediction(ctx, backup, m, elegida=False, backtest=False, deadline=None)
        log.info(f'Respaldo: {o.message}')
        path = ctx.store.scores_path(source, m)
    t = pq.read_table(path).to_pandas()
    t = t.sort_values(['score', 'numero_de_cliente'], ascending=[False, True])
    t['posicion'] = np.arange(1, len(t) + 1)
    t['estrategia'] = source
    out = t.rename(columns={'score': 'probabilidad'})[['numero_de_cliente', 'probabilidad', 'enviar', 'posicion',
                                                       'estrategia']]
    out['numero_de_cliente'] = out['numero_de_cliente'].astype('int64')     # nunca en notación científica
    out['probabilidad'] = out['probabilidad'].round(6)
    dest = s.output_path / f'churn_{m}.csv'
    tmp = tmp_path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.sort_values('numero_de_cliente').to_csv(tmp, index=False)
    commit(tmp, dest)
    problems = _check_output(dest, pq.read_table(ctx.store.raw_path(m), columns=['numero_de_cliente'])
                             .column(0).to_numpy(), s.n_send)
    if problems:
        ctx.alert('grave', 'salida', f'{dest.name} con problemas de formato: ' + '; '.join(problems))
    elapsed = time.time() - ctx.state['started']
    ctx.state['delivered_seconds'] = elapsed
    ctx.state['delivered_by'] = source
    log.info(f'Salida: {dest} ({elapsed / 60:,.1f} min desde que se lanzó la corrida)')
    return Outcome(f'{dest.name}: {len(out):,} clientes, {int(out.enviar.sum()):,} con enviar = 1 ({source}); '
                   f'entregada a los {elapsed / 60:,.1f} min; formato: '
                   + ('OK.' if not problems else 'CON PROBLEMAS (ver alertas).'))


def predict_step(name: str, elegida: bool):
    def step(ctx) -> Outcome:
        strategy = get_strategy(name, ctx)
        # La elegida corre contra el reloj (no empieza una semilla que terminaría después del límite).
        deadline = ctx.state.get('deadline') if elegida else None
        return run_prediction(ctx, strategy, ctx.month, elegida, backtest=False, deadline=deadline)
    return step


def backtest_step(ctx) -> Outcome:
    """Predice los meses 2019 de backtest de cada estrategia (201911 y 201912), como si el pipeline ya corriera,
    con todas sus semillas. Con 202001 se mide 201911; con 202002, 201912."""
    msgs = []
    for name in ctx.settings.strategies:
        strategy = get_strategy(name, ctx)
        for m in strategy.backtest_months():
            if not ctx.store.has_month(m):
                raise StopRun(f'Para el backtest falta cargar el mes {m}')
            t0 = time.perf_counter()
            o = run_prediction(ctx, strategy, m, elegida=name == ctx.settings.champion, backtest=True, deadline=None)
            log.info(f'[backtest] {o.message} ({time.perf_counter() - t0:,.0f} s)')
            msgs.append(f'{name} {m}')
    return Outcome('Backtest: ' + ', '.join(msgs) + '.')
