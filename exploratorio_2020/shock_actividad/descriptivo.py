"""¿Los clientes cambian su actividad en los shocks (devaluación ago-2019, cuarentena mar/abr-2020)? Descriptivo.

Pregunta de KSZ (07/12/2026). Para cada mes de 201901 a 202009 (sin 201910, que no se mira) y SOLO clientes que
siguen (CONTINUA en 2019; en 2020 todos, porque ahí no usamos la clase: el 99 % sigue igual), con R1 aplicado:
  % que usa cada cosa y mediana entre los que la usan. Ej.: % que vende dólares en el mes y monto mediano vendido.
Si agosto 2019 y marzo/abril 2020 saltan en los que se quedan, el shock "imita" a una baja.
Uso (desde py):  .venv/Scripts/python.exe -u exploratorio_2020/shock_actividad/descriptivo.py
"""
import importlib.util
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
spec = importlib.util.spec_from_file_location('rc', RAIZ / 'auto_research' / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
rp = rc.rp

VARIABLES = ['ctrx_quarter', 'ctarjeta_visa_transacciones', 'mtarjeta_visa_consumo', 'ctarjeta_debito_transacciones',
             'catm_trx', 'ccajas_transacciones', 'chomebanking_transacciones', 'cmobile_app_trx', 'cforex_sell',
             'mforex_sell', 'cforex_buy', 'mcaja_ahorro_dolares', 'mcaja_ahorro', 'mcuenta_corriente', 'mpayroll',
             'mplazo_fijo_dolares', 'mplazo_fijo_pesos', 'ctransferencias_emitidas']


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    meses = sorted(int(p.stem) for p in rp.HISTORIA.glob('*.parquet') if int(p.stem) != 201910)
    rotas = {m: v for m, v in rp.detectar_rotas(max(meses)).items() if v}
    meses_df = {m: pd.read_parquet(rp.HISTORIA / f'{m}.parquet').set_index('numero_de_cliente') for m in meses}
    rp.reparar(meses_df, rotas, 'R1')
    clases = rc.ri.clases_2019()
    filas = []
    for m in meses:
        d = meses_df[m]
        if m in set(clases.foto_mes):                           # 2019 con clase: solo CONTINUA
            cl = clases[clases.foto_mes == m].set_index('numero_de_cliente')['clase_ternaria'].reindex(d.index)
            d = d[cl == 'CONTINUA']
        fila = {'mes': m, 'clientes': len(d)}
        for v in VARIABLES:
            x = d[v].astype('float64')
            usa = x.fillna(0) != 0
            fila[f'{v}_pct'] = round(100 * usa.mean(), 1)
            fila[f'{v}_med'] = round(float(x[usa].median()), 1) if usa.any() else None
        filas.append(fila)
    t = pd.DataFrame(filas).set_index('mes')
    t.to_csv(AQUI / 'evolucion_continua.csv')
    pd.set_option('display.width', 250)
    pd.set_option('display.max_columns', 60)
    print('Variables reparadas con R1 por mes:', {m: len(v) for m, v in rotas.items()})
    print(t.T.to_string())


if __name__ == '__main__':
    main()
