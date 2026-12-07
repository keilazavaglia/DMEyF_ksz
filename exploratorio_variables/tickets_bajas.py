"""Evolución del ticket promedio (monto ÷ cantidad) de los BAJA+2 de agosto y septiembre 2019,
mes a mes desde enero, contra los CONTINUA de ese mismo mes (pedido de KSZ, 07/12/2026).

- Clase por presencia: BAJA+2 en m = está en m y en m+1, y no está en m+2. CONTINUA = está en m+2.
  (De 201910 y 201911 solo se leen los números de cliente, para saber quién sigue; ningún valor.)
- Ticket de un cliente en un mes = monto ÷ cantidad, solo si la cantidad es > 0 (si no, no entra).
- Por grupo y mes: mediana y promedio del ticket, y % del grupo que usa el producto ese mes.
- Solo descriptivo. Agosto y septiembre son meses del juez: mirar sus bajas para elegir variables
  los "gasta" un poco (ver el aviso en el mensaje). Octubre 2019 no se mira.
"""
import pandas as pd

ARCHIVO = 'C:/Users/keila/datos/competencia_02_2019.parquet'
MESES_VALORES = list(range(201901, 201910))     # enero a septiembre
TICKETS = {   # nombre: (monto, cantidad)
    'Sueldo': (['mpayroll', 'mpayroll2'], ['cpayroll_trx', 'cpayroll2_trx']),
    'Consumo Visa': (['mtarjeta_visa_consumo'], ['ctarjeta_visa_transacciones']),
    'Consumo Master': (['mtarjeta_master_consumo'], ['ctarjeta_master_transacciones']),
    'Transf. recibidas': (['mtransferencias_recibidas'], ['ctransferencias_recibidas']),
    'Transf. emitidas': (['mtransferencias_emitidas'], ['ctransferencias_emitidas']),
    'Débitos automáticos': (['mcuenta_debitos_automaticos'], ['ccuenta_debitos_automaticos']),
    'Pago mis cuentas': (['mpagomiscuentas'], ['cpagomiscuentas']),
    'Extracción cajero': (['mextraccion_autoservicio'], ['cextraccion_autoservicio']),
}
columnas = ['numero_de_cliente', 'foto_mes'] + sorted({c for m, q in TICKETS.values() for c in m + q})

# Quién está en cada mes (para la clase)
ids = pd.read_parquet(ARCHIVO, columns=['numero_de_cliente', 'foto_mes'])
presentes = {m: set(g['numero_de_cliente']) for m, g in ids.groupby('foto_mes')}

def grupos(m, m1, m2):
    en_m = presentes[m]
    baja2 = {c for c in en_m if c in presentes[m1] and c not in presentes[m2]}
    continua = {c for c in en_m if c in presentes[m2]}
    return baja2, continua

cohortes = {}
for etiqueta, (m, m1, m2) in {'agosto': (201908, 201909, 201910), 'septiembre': (201909, 201910, 201911)}.items():
    b, c = grupos(m, m1, m2)
    cohortes[f'BAJA+2 {etiqueta}'] = b
    cohortes[f'CONTINUA {etiqueta}'] = c
    print(f'{etiqueta}: {len(b)} BAJA+2, {len(c)} CONTINUA')

datos = pd.read_parquet(ARCHIVO, columns=columnas)
datos = datos[datos['foto_mes'].isin(MESES_VALORES)]

filas = []
for nombre, (montos, cants) in TICKETS.items():
    monto = datos[montos].sum(axis=1)
    cant = datos[cants].sum(axis=1)
    t = pd.DataFrame({'cliente': datos['numero_de_cliente'], 'mes': datos['foto_mes'],
                      'ticket': monto / cant.where(cant > 0)})
    for grupo, clientes in cohortes.items():
        tope = 201908 if 'agosto' in grupo else 201909   # hasta el mes en que es BAJA+2
        g = t[t['cliente'].isin(clientes) & (t['mes'] <= tope)]
        r = g.groupby('mes').agg(mediana=('ticket', 'median'), promedio=('ticket', 'mean'),
                                 usan=('ticket', 'count'), clientes=('ticket', 'size'))
        for mes, x in r.iterrows():
            filas.append({'ticket': nombre, 'grupo': grupo, 'mes': mes, 'mediana': x['mediana'],
                          'promedio': x['promedio'], 'pct_usa': 100 * x['usan'] / x['clientes']})
res = pd.DataFrame(filas)
res.to_csv('exploratorio_variables/resultados/tickets_bajas.csv', index=False)
pd.set_option('display.width', 250)
for nombre in TICKETS:
    print(f'\n== {nombre} ==')
    r = res[res['ticket'] == nombre]
    for col in ['mediana', 'promedio', 'pct_usa']:
        print(col)
        print(r.pivot(index='grupo', columns='mes', values=col).round(0 if col != 'pct_usa' else 1).to_string())
