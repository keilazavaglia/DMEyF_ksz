"""Pasos de evaluación del flujo mensual.

  medir_meses_con_clase   ganancia y AUC reales de cada predicción guardada cuyo mes ya tiene clase completa
                          (normalmente M-2; en la primera corrida de 2020, el backtest de 201911)
  cerrar_mes              registra el archivo como procesado y controla el límite de 15 minutos
                          (medido hasta que se escribió la salida)

AUC: con BAJA+2 como positivo (lo que cuenta la ganancia).
Ganancia real: la de los clientes con enviar = 1. También se guarda la curva entera (0,1 % a 20 % de clientes)
y su máximo, para ver si el porcentaje fijado se quedó corto o largo.
"""
import time
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from config import Outcome, log
from storage import now

from .metrics import SHARE_GRID, auc, profit_at_shares, profit_curve


def complete_months(store) -> list[int]:
    t = pq.read_table(store.labels_path, columns=['foto_mes', 'clase_ternaria']).to_pandas()
    unknown = t.groupby('foto_mes')['clase_ternaria'].apply(lambda c: c.isna().any())
    return sorted(int(m) for m, u in unknown.items() if not u)


def measure(ctx) -> Outcome:
    store, db, s = ctx.store, ctx.db, ctx.settings
    complete = set(complete_months(store))
    pending = [(st, m, bt) for st, m, bt in db.query('SELECT strategy, month, backtest FROM predictions ORDER BY month')
               if m in complete and not db.query('SELECT 1 FROM real_metrics WHERE strategy=? AND month=?', (st, m))]
    if not pending:
        return Outcome('No hay predicciones nuevas con clase completa para medir.')
    labels = pq.read_table(store.labels_path, filters=[('foto_mes', 'in', sorted({m for _, m, _ in pending}))])
    lab = labels.to_pandas()
    msgs = []
    for strategy, m, backtest in pending:
        sc = pq.read_table(store.scores_path(strategy, m)).to_pandas()
        lm = lab[lab.foto_mes == m]
        if not np.array_equal(lm.numero_de_cliente.to_numpy(), sc.numero_de_cliente.to_numpy()):
            lm = lm.set_index('numero_de_cliente').loc[sc.numero_de_cliente].reset_index()
        baja2 = (lm.clase_ternaria.to_numpy() == 'BAJA+2').astype(np.int8)
        ids, scores, sent = sc.numero_de_cliente.to_numpy(), sc.score.to_numpy(), sc.enviar.to_numpy()
        curve = profit_curve(baja2, scores, ids, s.profit_hit, s.profit_cost)
        n_sent = int(sent.sum())
        grid = profit_at_shares(baja2, scores, ids, s.profit_hit, s.profit_cost)
        k = int(np.argmax(grid))
        kb = int(np.argmax(curve))
        row = {'strategy': strategy, 'month': m, 'backtest': backtest, 'auc': auc(baja2, scores),
               'profit': float(curve[n_sent - 1]), 'n_sent': n_sent, 'baja2_sent': int(baja2[sent == 1].sum()),
               'baja2_total': int(baja2.sum()), 'profit_peak': float(grid[k]), 'share_peak': float(SHARE_GRID[k]),
               'n_best': kb + 1, 'profit_best': float(curve[kb]),
               'measured_in_run': ctx.run_id, 'created_at': now()}
        db.replace_rows('real_metrics', {'strategy': strategy, 'month': m}, [row])
        db.replace_rows('profit_curves', {'strategy': strategy, 'month': m},
                        [{'strategy': strategy, 'month': m, 'share': float(x), 'profit': float(p)}
                         for x, p in zip(SHARE_GRID, grid)])
        msgs.append(f'{strategy} {m}: {row["profit"] / 1e6:,.1f} M, AUC {row["auc"]:.4f}')
        log.info(f'Ganancia real {strategy} {m}: {row["profit"] / 1e6:,.1f} M ({row["baja2_sent"]} BAJA+2 de '
                 f'{n_sent:,} contactos); máximo posible {row["profit_peak"] / 1e6:,.1f} M al {row["share_peak"]:.1%}')
    _cut_alarm(ctx)
    return Outcome('Medido: ' + '; '.join(msgs) + '.')


# Alarma de corte (cambio nuestro, 06/12): si el N óptimo de la elegida queda fuera de [N/2, 2N] dos meses medidos
# seguidos, se avisa. NO cambia el corte solo: en 2020 (exploratorio) mover el corte según óptimos pasados perdió
# contra el fijo. Es una señal para decidir a mano.
def _cut_alarm(ctx):
    s = ctx.settings
    rows = ctx.db.query('SELECT month, n_best FROM real_metrics WHERE strategy=? ORDER BY month DESC LIMIT 2',
                        (s.champion,))
    low, high = s.n_send / 2, s.n_send * 2
    if len(rows) == 2 and all(n is not None and not (low <= n <= high) for _, n in rows):
        ctx.alert('aviso', 'corte', f'El N óptimo de {s.champion} quedó fuera de {low:,.0f}–{high:,.0f} dos meses '
                  f'seguidos ({rows[1][0]}: {rows[1][1]:,}; {rows[0][0]}: {rows[0][1]:,}). El corte sigue en '
                  f'{s.n_send:,}: revisar si hay que cambiarlo.')


def close_month(ctx) -> Outcome:
    """Registra el archivo como procesado y controla el tiempo. Cambio nuestro: la consigna cuenta los 15 min hasta
    la salida Y el reporte actualizado, así que se controla la corrida completa (con S2 y S3), no solo la salida."""
    s, m = ctx.settings, ctx.month
    total = time.time() - ctx.state['started']
    delivered = ctx.state.get('delivered_seconds')
    limit = s.time_limit_minutes * 60
    ctx.db.register_file(ctx.state['sha256'], Path(ctx.args['input_file']).name, m, ctx.run_id)
    if total > limit:
        ctx.alert('grave', 'tiempo', f'El mes terminó (salida + reporte) a los {total / 60:,.1f} min: supera el '
                  f'límite de {s.time_limit_minutes:g} min')
    return Outcome(f'Mes {m}: ' + (f'salida a los {delivered / 60:,.1f} min; ' if delivered else 'sin salida (mes de '
                   f'historia); ') + f'corrida completa {total / 60:,.1f} min (límite {s.time_limit_minutes:g} min).')
