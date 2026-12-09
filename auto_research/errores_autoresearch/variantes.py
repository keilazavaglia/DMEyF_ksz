"""Componentes (hipótesis) del auto-research del error. Cada uno es un cambio sobre la base (ver comun.py).

Las columnas nuevas se calculan DESPUÉS de R1 (meses_df ya reparado) y solo con meses <= x (sin fuga).
Ejemplo de H4: un cliente con plazo fijo en marzo y abril, y sin plazo fijo en junio -> en junio
tenencia_cerrados3 cuenta 1 (lo tuvo en algún mes de m-3..m-1 y hoy no).
"""
from types import SimpleNamespace

import numpy as np
import pandas as pd

import comun as c


def serie(meses_df, x, col, k, index):
    """Matriz (clientes x k) con el valor de `col` en x, x-1, ..., x-(k-1). Vacío si el mes no está o el
    cliente no estaba ese mes."""
    out = np.full((len(index), k), np.nan, dtype='float64')
    for j in range(k):
        mm = c.rp.mes_mas(x, -j)
        if mm in meses_df and col in meses_df[mm].columns:
            out[:, j] = meses_df[mm][col].reindex(index).to_numpy('float64')
    return out


# ---------------------------------------------------------------- H4: productos cerrados / abiertos
TENENCIA = ['ctarjeta_visa', 'ctarjeta_master', 'ctarjeta_debito', 'cprestamos_personales',
            'cprestamos_prendarios', 'cprestamos_hipotecarios', 'cplazo_fijo', 'cinversion1', 'cinversion2',
            'cseguro_vida', 'cseguro_auto', 'cseguro_vivienda', 'cseguro_accidentes_personales', 'ccaja_seguridad',
            'cpayroll_trx', 'ccuenta_debitos_automaticos', 'ctarjeta_visa_debitos_automaticos',
            'ctarjeta_master_debitos_automaticos', 'cpagodeservicios', 'cpagomiscuentas', 'mcaja_ahorro_dolares',
            'ccuenta_corriente', 'ccaja_ahorro']
INVERSION = ['cplazo_fijo', 'cinversion1', 'cinversion2', 'mcaja_ahorro_dolares']
SERVICIOS = ['cpayroll_trx', 'ccuenta_debitos_automaticos', 'ctarjeta_visa_debitos_automaticos',
             'ctarjeta_master_debitos_automaticos', 'cpagodeservicios', 'cpagomiscuentas']


def extra_productos(meses_df, x, index):
    tiene_hoy, cerrado, abierto, tiene_ant3 = [], {}, {}, []
    for col in TENENCIA:
        s = serie(meses_df, x, col, 4, index)               # x, x-1, x-2, x-3
        hoy = s[:, 0] > 0
        previo = s[:, 1:]
        algun_previo = np.nanmax(np.where(np.isnan(previo), -np.inf, previo), axis=1) > 0
        hay_previo = ~np.isnan(previo).all(axis=1)
        nunca_previo = hay_previo & ~algun_previo
        cerrado[col] = algun_previo & ~hoy & ~np.isnan(s[:, 0])
        abierto[col] = nunca_previo & hoy
        tiene_hoy.append(hoy)
        tiene_ant3.append(np.where(np.isnan(s[:, 3]), np.nan, s[:, 3] > 0))
    hoy_n = np.sum(tiene_hoy, axis=0).astype('float32')
    ant3 = np.array(tiene_ant3)
    ant3_n = np.where(np.isnan(ant3).all(axis=0), np.nan, np.nansum(ant3, axis=0))
    return pd.DataFrame({
        'tenencia_n': hoy_n,
        'tenencia_cerrados3': np.sum([cerrado[v] for v in TENENCIA], axis=0),
        'tenencia_abiertos3': np.sum([abierto[v] for v in TENENCIA], axis=0),
        'tenencia_neto3': hoy_n - ant3_n,
        'inversion_cerrada3': np.sum([cerrado[v] for v in INVERSION], axis=0),
        'servicios_cerrados3': np.sum([cerrado[v] for v in SERVICIOS], axis=0),
    }, index=index).astype('float32')


# ---------------------------------------------------------------- H5: rojo / vacío crónico (6 meses)
def _racha(cond):
    """Meses seguidos con cond verdadera, contando desde x hacia atrás."""
    r = np.zeros(cond.shape[0])
    vivo = np.ones(cond.shape[0], bool)
    for j in range(cond.shape[1]):
        vivo &= cond[:, j]
        r += vivo
    return r


def extra_cronico(meses_df, x, index):
    k = 6
    saldo = serie(meses_df, x, 'mcuentas_saldo', k, index)
    ca = serie(meses_df, x, 'mcaja_ahorro', k, index)
    cons = serie(meses_df, x, 'mtarjeta_visa_consumo', k, index) + \
        np.nan_to_num(serie(meses_df, x, 'mtarjeta_master_consumo', k, index))
    pay = serie(meses_df, x, 'cpayroll_trx', k, index)
    presente = ~np.isnan(saldo)
    rojo = (saldo < 0) & presente
    return pd.DataFrame({
        'meses_presente6': presente.sum(1),
        'meses_rojo6': rojo.sum(1),
        'racha_rojo': _racha(rojo),
        'meses_ca_vacia6': ((ca <= 0) & presente).sum(1),
        'racha_ca_vacia': _racha((ca <= 0) & presente),
        'meses_sin_consumo6': ((cons <= 0) & presente).sum(1),
        'meses_sin_sueldo6': ((pay <= 0) & presente).sum(1),
    }, index=index).astype('float32')


# ---------------------------------------------------------------- extra del estudio: volatilidad (6 meses)
def extra_volatilidad(meses_df, x, index):
    out = {}
    for col in ['ctrx_quarter', 'mcuentas_saldo', 'mtarjeta_visa_consumo', 'mcaja_ahorro']:
        s = serie(meses_df, x, col, 6, index)
        n = (~np.isnan(s)).sum(1)
        with np.errstate(invalid='ignore', divide='ignore'):
            out[f'{col}_cv6'] = np.where(n >= 3, np.nanstd(s, 1) / (np.abs(np.nanmean(s, 1)) + 1), np.nan)
    return pd.DataFrame(out, index=index).astype('float32')


def candidatas(meses_df, x, index):
    """Todas las columnas candidatas, para el estudio de la Fase 1."""
    return pd.concat([extra_productos(meses_df, x, index), extra_cronico(meses_df, x, index),
                      extra_volatilidad(meses_df, x, index)], axis=1)


COMPONENTES = {
    'H4_productos': SimpleNamespace(nombre='H4_productos', extra=extra_productos, hist=4),
    'H5_cronico': SimpleNamespace(nombre='H5_cronico', extra=extra_cronico, hist=6),
    'volatilidad': SimpleNamespace(nombre='volatilidad', extra=extra_volatilidad, hist=6),
}
