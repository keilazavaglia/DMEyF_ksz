"""Dos pruebas en serie contra el modelo 4m (plan en plan.md): tickets de todos los productos y rojo ÷ deuda total.

  tickets    : monto ÷ cantidad del mes para 20 pares (vacío si la cantidad es 0). Ej.: consumo Visa 30.000 en
               10 compras -> ticket 3.000. 20 columnas.
  rojo_deuda : rojo = parte negativa de mcuenta_corriente; deuda = rojo + saldo Visa + saldo Master (positivos);
               rojo ÷ deuda (vacío si no debe nada), con lag 1 y 2 y diferencias 1 y 2. 5 columnas.
Reutiliza rechequeo_4m/correr.py (R1, 602 variables, entrenamiento, control, juez).
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/ticket_rojo_4m/correr.py
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('rechequeo_4m', AQUI.parent / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

SALIDA = Path('C:/Users/keila/datos/ticket_rojo_4m')
VARIANTES = ['tickets', 'rojo_deuda']
PARES = {  # nombre: (monto, cantidad)
    'visa_trx': ('mtarjeta_visa_consumo', 'ctarjeta_visa_transacciones'),
    'master_trx': ('mtarjeta_master_consumo', 'ctarjeta_master_transacciones'),
    'visa_consumos': ('Visa_mconsumototal', 'Visa_cconsumos'),
    'master_consumos': ('Master_mconsumototal', 'Master_cconsumos'),
    'debito': ('mautoservicio', 'ctarjeta_debito_transacciones'),
    'payroll': ('mpayroll', 'cpayroll_trx'),
    'payroll2': ('mpayroll2', 'cpayroll2_trx'),
    'visa_debaut': ('mttarjeta_visa_debitos_automaticos', 'ctarjeta_visa_debitos_automaticos'),
    'master_debaut': ('mttarjeta_master_debitos_automaticos', 'ctarjeta_master_debitos_automaticos'),
    'pagodeservicios': ('mpagodeservicios', 'cpagodeservicios'),
    'pagomiscuentas': ('mpagomiscuentas', 'cpagomiscuentas'),
    'transf_recibidas': ('mtransferencias_recibidas', 'ctransferencias_recibidas'),
    'transf_emitidas': ('mtransferencias_emitidas', 'ctransferencias_emitidas'),
    'extraccion': ('mextraccion_autoservicio', 'cextraccion_autoservicio'),
    'cheques_dep': ('mcheques_depositados', 'ccheques_depositados'),
    'cheques_emi': ('mcheques_emitidos', 'ccheques_emitidos'),
    'forex_buy': ('mforex_buy', 'cforex_buy'),
    'forex_sell': ('mforex_sell', 'cforex_sell'),
    'atm': ('matm', 'catm_trx'),
    'atm_other': ('matm_other', 'catm_trx_other'),
}
extra_original = rc.extra


def tickets(d, index):
    cols = {}
    for nombre, (m, c) in PARES.items():
        cant = d[c].astype('float64')
        cols[f'ticket_{nombre}'] = (d[m].astype('float64') / cant.where(cant > 0)).astype('float32')
    return pd.DataFrame(cols).reindex(index)


def rojo_deuda(meses_df, x, index):
    if x not in meses_df:
        return pd.Series(np.nan, index=index, dtype='float32')
    d = meses_df[x]
    pos = lambda c: d[c].astype('float64').fillna(0).clip(lower=0)
    rojo = (-d['mcuenta_corriente'].astype('float64')).clip(lower=0)
    deuda = rojo + pos('Visa_msaldototal') + pos('Master_msaldototal')
    return (rojo / deuda.where(deuda > 0)).reindex(index).astype('float32')


def extra(variante, meses_df, x, index):
    if variante == 'tickets':
        return tickets(meses_df[x], index)
    if variante == 'rojo_deuda':
        act = rojo_deuda(meses_df, x, index)
        cols = {'rojo_deuda': act}
        for k in (1, 2):
            ant = rojo_deuda(meses_df, rc.rp.mes_mas(x, -k), index)
            cols[f'rojo_deuda_lag{k}'] = ant
            cols[f'rojo_deuda_dif{k}'] = (act - ant).astype('float32')
        return pd.DataFrame(cols, index=index)
    return extra_original(variante, meses_df, x, index)


rc.extra = extra


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rc.rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    rc.SALIDA = SALIDA
    rc.control(clases, rotas)
    ruta = AQUI / 'resultado.json'
    res = json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else {}
    for v in VARIANTES:
        if v in res:
            continue
        rc.entrenar(v, clases, rotas, SALIDA / v)
        f = res[v] = rc.o4.informe(f'modelo 4m + {v}', SALIDA / v, rc.REFERENCIA, clases)
        ruta.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding='utf-8')
        por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in rc.ts.MESES)
        print(f'{v}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
              f'Δ 3.900 media {f["delta_3900_media"] / 1e6:+.2f} M | Δ AUC media {f["delta_auc_media"]:+.4f} | '
              f'top5k {f["delta_top5k_media"]:+.1f}', flush=True)


if __name__ == '__main__':
    main()
