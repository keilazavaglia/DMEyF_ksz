"""Evolución mensual (de m-6 a m) de variables por grupo del análisis de errores (pedido de KSZ, 07/12/2026).

Grupos como en correr.py (lista de 4.100 del modelo 4m en 201907, 201908 y 201909): TP (bajas atrapadas),
FN (bajas perdidas), FP (falsas alarmas) y TN (CONTINUA fuera de la lista, muestra de 20.000 por mes).
Los 3 meses se juntan alineados por "meses antes del mes de la baja" (k = -6 ... 0).
Por grupo y k: % que usa (valor distinto de 0), mediana entre los que usan, promedio y mediana de todos.
Variables con R1 (rotas reparadas), como las ve el modelo. Solo descriptivo. Octubre no se lee.
Uso (desde py):  .venv/Scripts/python.exe -u auto_research/errores_4m/evolucion.py
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('errores_4m', AQUI / 'correr.py')
er = importlib.util.module_from_spec(spec)
spec.loader.exec_module(er)
rc, rp, o4 = er.rc, er.rp, er.o4

VARIABLES = {
    'Inversiones': ['cplazo_fijo', 'mplazo_fijo_pesos', 'mplazo_fijo_dolares', 'cinversion1', 'minversion1_pesos',
                    'minversion1_dolares', 'cinversion2', 'minversion2'],
    'Dólares': ['mcaja_ahorro_dolares', 'cforex_buy', 'mforex_buy', 'cforex_sell', 'mforex_sell'],
    'Saldos': ['mcaja_ahorro', 'mcuenta_corriente', 'mcuentas_saldo', 'cdescubierto_preacordado'],
    'Sueldo y préstamos': ['mpayroll', 'cpayroll_trx', 'mprestamos_personales', 'cprestamos_personales'],
    'Tarjetas': ['mtarjeta_visa_consumo', 'ctarjeta_visa_transacciones', 'Visa_msaldototal', 'Visa_mlimitecompra'],
    'Actividad': ['ctrx_quarter', 'chomebanking_transacciones', 'mtransferencias_emitidas',
                  'mtransferencias_recibidas', 'mextraccion_autoservicio', 'cproductos', 'mrentabilidad'],
}
TODAS = [v for vs in VARIABLES.values() for v in vs]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    clases = rc.ri.clases_2019()
    pred = o4.pred_de(rc.REFERENCIA)
    necesarios = sorted({rp.mes_mas(m, -k) for m in er.MESES for k in range(7)})
    # Se leen todas las columnas: la reparación R1 necesita las variables rotas aunque no se muestren
    meses_df = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in necesarios}
    rp.reparar(meses_df, rotas, 'R1')
    rng = np.random.default_rng(er.SEMILLA)
    partes = []
    for m in er.MESES:
        p = pred(m).set_index('numero_de_cliente')['prob']
        cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(p.index)
        lista = p.rank(ascending=False, method='first') <= er.CORTE
        g = pd.Series(None, index=p.index, dtype=object)
        g[(cl == 'BAJA+2') & lista] = 'TP'
        g[(cl == 'BAJA+2') & ~lista] = 'FN'
        g[(cl == 'CONTINUA') & lista] = 'FP'
        tn = g.index[(cl == 'CONTINUA') & ~lista]
        g[rng.choice(tn, size=er.N_TN, replace=False)] = 'TN'
        g = g.dropna()
        for k in range(-6, 1):
            x = meses_df[rp.mes_mas(m, k)][TODAS].reindex(g.index)     # vacío si el cliente no estaba ese mes
            x['grupo'], x['k'] = g.to_numpy(), k
            partes.append(x)
    d = pd.concat(partes)
    filas = []
    for (grupo, k), s in d.groupby(['grupo', 'k']):
        for v in TODAS:
            col = s[v].astype('float64')
            usa = col.notna() & (col != 0)
            filas.append({'grupo': grupo, 'k': k, 'variable': v, 'clientes': int(col.notna().sum()),
                          'pct_usa': 100 * usa.sum() / max(col.notna().sum(), 1),
                          'mediana_usan': col[usa].median(), 'promedio': col.mean(), 'mediana': col.median()})
    r = pd.DataFrame(filas)
    (AQUI / 'resultados').mkdir(exist_ok=True)
    r.to_csv(AQUI / 'resultados' / 'evolucion.csv', index=False)
    pd.set_option('display.width', 250)
    orden = ['TP', 'FN', 'FP', 'TN']
    for familia, vs in VARIABLES.items():
        print(f'\n######## {familia}')
        for v in vs:
            t = r[r.variable == v]
            for medida in ['pct_usa', 'mediana_usan']:
                tab = t.pivot(index='grupo', columns='k', values=medida).reindex(orden)
                print(f'{v} — {medida}')
                print(tab.round(1 if medida == 'pct_usa' else 0).to_string())


if __name__ == '__main__':
    main()
