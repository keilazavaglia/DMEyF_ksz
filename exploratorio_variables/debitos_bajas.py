"""Cuántos BAJA+2 tienen débito automático (cuenta, Visa, Master, alguno) y ticket de débitos de la cuenta,
en el mes en que son BAJA+2 y 5 meses antes. Meses de train (201903-06, clase guardada) y del juez (ago/sep,
clase por presencia). Descriptivo, pedido de KSZ 07/12/2026."""
import pandas as pd

ARCH = 'C:/Users/keila/datos/competencia_02_2019.parquet'
COLS = ['numero_de_cliente', 'foto_mes', 'ccuenta_debitos_automaticos', 'mcuenta_debitos_automaticos',
        'ctarjeta_visa_debitos_automaticos', 'ctarjeta_master_debitos_automaticos']
d = pd.read_parquet(ARCH, columns=COLS)
pres = {m: set(g.numero_de_cliente) for m, g in d.groupby('foto_mes')}
d = d[d.foto_mes <= 201909]

def siguiente(m, k):
    a, mm = divmod(m - 1 + k - 100 * (m // 100) + 100 * (m // 100), 1)
    y, mo = m // 100, m % 100 + k
    while mo > 12: y, mo = y + 1, mo - 12
    while mo < 1: y, mo = y - 1, mo + 12
    return y * 100 + mo

filas = []
for m in [201903, 201904, 201905, 201906, 201908, 201909]:
    en = pres[m]; m1, m2 = siguiente(m, 1), siguiente(m, 2)
    baja2 = {c for c in en if c in pres[m1] and c not in pres[m2]}
    cont = {c for c in en if c in pres[m2]}
    for grupo, ids in [('BAJA+2', baja2), ('CONTINUA', cont)]:
        for k, etiqueta in [(-5, 'm-5'), (0, 'm')]:
            x = d[(d.foto_mes == siguiente(m, k)) & d.numero_de_cliente.isin(ids)]
            cu = x.ccuenta_debitos_automaticos > 0
            vi = x.ctarjeta_visa_debitos_automaticos > 0
            ma = x.ctarjeta_master_debitos_automaticos > 0
            t = x.mcuenta_debitos_automaticos[cu] / x.ccuenta_debitos_automaticos[cu]
            filas.append({'mes_baja': m, 'grupo': grupo, 'cuando': etiqueta, 'clientes': len(x),
                          'cuenta_n': int(cu.sum()), 'cuenta_%': 100 * cu.mean(), 'visa_%': 100 * vi.mean(),
                          'master_%': 100 * ma.mean(), 'alguno_n': int((cu | vi | ma).sum()),
                          'alguno_%': 100 * (cu | vi | ma).mean(), 'ticket_cuenta_mediana': t.median()})
r = pd.DataFrame(filas)
pd.set_option('display.width', 250)
print(r.round(1).to_string(index=False))
