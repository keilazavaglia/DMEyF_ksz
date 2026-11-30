"""Script 1 del análisis general: describe el dataset de la competencia 02 (2019).

Qué hace (no entrena nada, solo cuenta):
- Tamaño: filas, columnas, clientes distintos, filas por mes.
- Clase: cuántos CONTINUA / BAJA+1 / BAJA+2 hay por mes (y el %).
- Faltantes: % de vacíos por variable, y variables "rotas" (todo vacío o todo cero en algún mes).
- Familias: agrupa las variables por tema (rentabilidad, cuentas, tarjetas, canales, ...) y por tipo
  (monto, cantidad, bandera, fecha...), con la descripción del diccionario.

Uso (desde la carpeta py):
  .venv/Scripts/python.exe analisis_dataset/describir.py
Salidas: analisis_dataset/salidas/*.csv y analisis_dataset/graficos/*.png
"""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')                      # dibuja a archivo, sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
PY = AQUI.parent
DATOS = Path('C:/Users/keila/datos/competencia_02_2019.parquet')
SALIDAS = AQUI / 'salidas'
GRAFICOS = AQUI / 'graficos'
IDS = ['numero_de_cliente', 'foto_mes', 'clase_ternaria']

# ---------------------------------------------------------------------------------------------
# Familias: reglas en orden (la primera que coincide gana). Se usan también en importancia.py.
# ---------------------------------------------------------------------------------------------
FAMILIAS = [
    ('Resumen tarjeta Visa', r'^Visa_'),
    ('Resumen tarjeta Master', r'^Master_'),
    ('Descuentos', r'descuentos'),
    ('Haberes, débitos automáticos y pagos', r'payroll|debitos_automaticos|pagodeservicios|pagomiscuentas'),
    ('Rentabilidad y comisiones', r'rentabilidad|comisiones|margen'),
    ('Préstamos', r'prestamos'),
    ('Inversiones (plazo fijo, fondos)', r'plazo_fijo|inversion'),
    ('Seguros y caja de seguridad', r'seguro|caja_seguridad'),
    ('Movimientos de dinero (transferencias, cheques, forex, extracciones)',
     r'transferencias|cheques|forex|extraccion'),
    ('Canales (cajero, sucursal, homebanking, app, call center)',
     r'callcenter|homebanking|cajas_|atm|ctrx_quarter|mobile_app'),
    ('Tarjetas: tenencia y consumo del mes', r'tarjeta|autoservicio'),
    ('Cuentas y saldos', r'cuenta|caja_ahorro|descubierto|cproductos|tcuentas'),
    ('Perfil del cliente', r'active_quarter|cliente_|internet'),
]


def familia_de(variable):
    for nombre, patron in FAMILIAS:
        if re.search(patron, variable):
            return nombre
    return 'Otras'


def tipo_de(variable):
    """Tipo según la convención de nombres del banco."""
    if variable in ('active_quarter', 'cliente_vip', 'internet'):
        return 'Tenencia / bandera'
    if variable in ('cliente_edad', 'cliente_antiguedad'):
        return 'Otro (estado, edad, antigüedad...)'
    v = re.sub(r'^(Visa|Master)_', '', variable)
    if re.match(r'^(f|F)', v):
        return 'Fecha (días)'
    if v.startswith('m'):
        return 'Monto ($)'
    if v.startswith('c'):
        return 'Cantidad'
    if v.startswith('t'):
        return 'Tenencia / bandera'
    return 'Otro (estado, edad, antigüedad...)'


def leer_diccionario():
    """Lee diccionario.ods; devuelve {variable: descripción} (vacío si no se puede)."""
    try:
        d = pd.read_excel(PY / 'diccionario.ods', engine='odf')
    except Exception as e:                  # noqa: BLE001
        print('No pude leer el diccionario:', e)
        return {}
    d.columns = [str(c).strip().lower() for c in d.columns]
    col_var = next((c for c in d.columns if 'campo' in c or 'variable' in c), d.columns[0])
    col_desc = next((c for c in d.columns if 'desc' in c or 'signif' in c), d.columns[-1])
    return dict(zip(d[col_var].astype(str).str.strip(), d[col_desc].astype(str).str.strip()))


def main():
    SALIDAS.mkdir(exist_ok=True)
    GRAFICOS.mkdir(exist_ok=True)
    df = pd.read_parquet(DATOS)
    if 'clase_ternaria' not in df.columns:
        # El parquet de 2019 no trae la clase: se calcula con la MISMA función del auto-research
        # (presencia del cliente en los 2 meses siguientes; 201911 y 201912 quedan sin clase).
        sys.path.insert(0, str(PY / 'auto_research'))
        from preparar_datos import calcular_clase
        df['clase_ternaria'] = calcular_clase(df)
    variables = [c for c in df.columns if c not in IDS]
    print(f'Filas: {len(df):,}  Columnas: {df.shape[1]}  Variables: {len(variables)}')
    print('Clientes distintos:', df['numero_de_cliente'].nunique())
    print('Tiene clase_ternaria:', 'clase_ternaria' in df.columns)

    # 1) Filas por mes y clase por mes -------------------------------------------------------
    if 'clase_ternaria' in df.columns:
        clase = pd.crosstab(df['foto_mes'], df['clase_ternaria'].fillna('(sin clase)'))
    else:
        clase = df.groupby('foto_mes').size().to_frame('filas')
    clase['total'] = clase.sum(axis=1)
    for c in ['BAJA+1', 'BAJA+2']:
        if c in clase.columns:
            clase[f'% {c}'] = (100 * clase[c] / clase['total']).round(3)
    clase.to_csv(SALIDAS / 'clase_por_mes.csv')
    print(clase.to_string())

    # Clientes que entran y salen entre meses (para entender la rotación de la cartera)
    por_mes = df.groupby('foto_mes')['numero_de_cliente'].apply(set)
    meses = list(por_mes.index)
    mov = []
    for a, b in zip(meses[:-1], meses[1:]):
        mov.append({'mes': b, 'clientes': len(por_mes[b]), 'nuevos': len(por_mes[b] - por_mes[a]),
                    'se_fueron_del_mes_anterior': len(por_mes[a] - por_mes[b])})
    pd.DataFrame(mov).to_csv(SALIDAS / 'altas_bajas_por_mes.csv', index=False)

    # 2) Faltantes y variables rotas -----------------------------------------------------------
    dic = leer_diccionario()
    na_mes = df.groupby('foto_mes')[variables].apply(lambda g: g.isna().mean() * 100).T   # var x mes
    cero_mes = df.groupby('foto_mes')[variables].apply(lambda g: (g.fillna(0) == 0).mean() * 100).T
    filas = []
    for v in variables:
        rotas = [m for m in na_mes.columns if na_mes.loc[v, m] == 100 or cero_mes.loc[v, m] == 100]
        serie = df[v]
        filas.append({
            'variable': v, 'familia': familia_de(v), 'tipo': tipo_de(v),
            'descripcion': dic.get(v, ''),
            'pct_vacios_total': round(serie.isna().mean() * 100, 2),
            'pct_vacios_max_mes': round(na_mes.loc[v].max(), 2),
            'pct_ceros': round((serie == 0).mean() * 100, 2),
            'valores_distintos': int(serie.nunique()),
            'meses_rotos': ' '.join(str(m) for m in rotas),
        })
    tabla = pd.DataFrame(filas)
    tabla.to_csv(SALIDAS / 'variables.csv', index=False)
    na_mes.round(2).to_csv(SALIDAS / 'vacios_por_mes.csv')

    fam = tabla.groupby('familia').agg(
        variables=('variable', 'size'),
        ejemplos=('variable', lambda s: ', '.join(s.head(4))),
        pct_vacios_medio=('pct_vacios_total', 'mean'),
        pct_ceros_medio=('pct_ceros', 'mean')).round(1).sort_values('variables', ascending=False)
    fam.to_csv(SALIDAS / 'familias.csv')
    pd.crosstab(tabla['familia'], tabla['tipo']).to_csv(SALIDAS / 'familia_por_tipo.csv')
    print(fam.to_string())
    print('Variables con algún mes roto:', (tabla['meses_rotos'] != '').sum())

    # 3) Algunos números del perfil (para dar contexto) ---------------------------------------
    resumen = df[['cliente_edad', 'cliente_antiguedad', 'cproductos', 'mrentabilidad', 'ctrx_quarter',
                  'mcuentas_saldo']].describe(percentiles=[.1, .5, .9]).T.round(1)
    if 'clase_ternaria' in df.columns:
        por_clase = df.groupby('clase_ternaria')[['cliente_edad', 'cliente_antiguedad', 'cproductos',
                                                  'mrentabilidad', 'ctrx_quarter', 'mcuentas_saldo']].median()
        por_clase.round(1).to_csv(SALIDAS / 'medianas_por_clase.csv')
        print(por_clase.round(1).to_string())
    resumen.to_csv(SALIDAS / 'resumen_perfil.csv')

    # 4) Gráficos -----------------------------------------------------------------------------
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    if 'BAJA+2' in clase.columns:
        fig, ax = plt.subplots(figsize=(9, 4))
        x = np.arange(len(clase))
        ax.bar(x - 0.2, clase['BAJA+1'], width=0.38, color='#eda100', label='BAJA+1 (se va el mes que viene)')
        ax.bar(x + 0.2, clase['BAJA+2'], width=0.38, color='#2a78d6', label='BAJA+2 (se va en 2 meses: la que se premia)')
        ax.set_xticks(x, [str(m) for m in clase.index], rotation=45)
        ax.set_ylabel('Clientes')
        ax.set_title('Bajas por mes (cada mes tiene ~123-134 mil CONTINUA; 201911-12 sin clase todavía)',
                     loc='left')
        ax.grid(axis='y', alpha=0.25)
        ax.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(GRAFICOS / 'bajas_por_mes.png', dpi=150)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    f = fam.sort_values('variables')
    ax.barh(f.index, f['variables'], color='#2a78d6')
    for i, v in enumerate(f['variables']):
        ax.text(v + 0.3, i, str(v), va='center', fontsize=9)
    ax.set_xlabel('Cantidad de variables originales')
    ax.set_title('Variables originales por familia', loc='left')
    fig.tight_layout()
    fig.savefig(GRAFICOS / 'familias.png', dpi=150)
    plt.close(fig)

    top_na = tabla.sort_values('pct_vacios_total', ascending=False).head(20).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(top_na['variable'], top_na['pct_vacios_total'], color='#eb6834')
    ax.set_xlabel('% de filas vacías (todo 2019)')
    ax.set_title('Las 20 variables con más vacíos', loc='left')
    fig.tight_layout()
    fig.savefig(GRAFICOS / 'vacios_top20.png', dpi=150)
    plt.close(fig)
    print('Listo.')


if __name__ == '__main__':
    main()
