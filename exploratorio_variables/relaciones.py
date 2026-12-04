"""Mapa de relaciones entre variables (exploratorio, para que KSZ elija combinaciones).

Qué hace, en cuatro partes (todas SOLO con meses de train del 73: 201903-201906;
201901-02 solo como historia de los lags; jul, ago, sep y oct 2019 no se leen):

 1. Correlación lineal (Pearson) y de rangos (Spearman) entre las 152 variables originales,
    en una muestra al azar de 100.000 filas (semilla fija).
 2. Dependencia no lineal: información mutua normalizada (NMI) con variables cortadas en
    deciles (el vacío y los empates, como el 0, quedan en su propio bin). Marca los pares
    con NMI alta y Spearman bajo: relación que no es "una sube, la otra sube".
 3. Relación dentro del modelo 73: entrena el 73 (mismas variables, hiperparámetros y 400
    árboles) con 3 semillas y cuenta qué pares de variables aparecen padre -> hijo en una
    misma rama, agrupando lags y deltas en su variable original. "Lift" = observado /
    esperado si las variables se eligieran sin importar la de arriba.
 4. Contexto con el target: AUC de cada variable sola (BAJA+1/BAJA+2 contra CONTINUA) y,
    como ejemplo, de algunas combinaciones de negocio. SOLO descriptivo: no sirve para
    elegir; lo que se elija se prueba con la regla de siempre (jul + ago + sep).

No toca el pipeline ni ningún modelo guardado. Salidas en exploratorio_variables/resultados/.
Uso (desde py/):  .venv/Scripts/python.exe exploratorio_variables/relaciones.py
"""
import importlib.util
import json
import re
import sys
import time
from itertools import combinations
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

PY = Path(__file__).resolve().parents[1]
AR = PY / 'auto_research'
DATOS = AR / 'datos'
SALIDA = Path(__file__).resolve().parent / 'resultados'

MESES_TRAIN = [201903, 201904, 201905, 201906]   # ventana del 73
MESES_HISTORIA = [201901, 201902]                # solo para lags y deltas
N_MUESTRA = 100_000
SEMILLA_MUESTRA = 2026
SEMILLAS_MODELO = [100, 101, 102]
N_BINS = 10
NO_VARIABLES = ['numero_de_cliente', 'foto_mes', 'clase_ternaria']

# Umbrales fijados ANTES de mirar resultados (para no acomodarlos a lo que salga)
UMBRAL_FUERTE = 0.7          # |Spearman| >= 0,7: casi la misma información (redundantes)
UMBRAL_MEDIA = 0.4           # 0,4 a 0,7: relacionadas
UMBRAL_NMI_NO_LINEAL = 0.3   # NMI >= 0,3 con |Spearman| < 0,3: relación no monótona
MIN_PARES_MODELO = 30        # un par del modelo se reporta si aparece >= 30 veces (sumando semillas)


# ----------------------------------------------------------------------------------------------
# Familias (productos), para ordenar y agrupar las tablas
# ----------------------------------------------------------------------------------------------
FAMILIAS = [  # (nombre, regla): se usa la primera que coincide
    ('Visa (detalle)', lambda c: c.startswith('Visa_')),
    ('Master (detalle)', lambda c: c.startswith('Master_')),
    ('Perfil', lambda c: c in {'active_quarter', 'cliente_vip', 'internet', 'cliente_edad',
                               'cliente_antiguedad', 'cproductos', 'tcuentas'}),
    ('Rentabilidad', lambda c: c in {'mrentabilidad', 'mrentabilidad_annual', 'mcomisiones',
                                     'mactivos_margen', 'mpasivos_margen'}),
    ('Sueldo', lambda c: 'payroll' in c),
    ('Préstamos', lambda c: 'prestamos' in c),
    ('Inversiones', lambda c: 'plazo_fijo' in c or 'inversion' in c),
    ('Seguros', lambda c: 'seguro' in c or c == 'ccaja_seguridad'),
    ('Débitos y pagos', lambda c: 'debitos_automaticos' in c or 'pagodeservicios' in c
                                  or 'pagomiscuentas' in c),
    ('Descuentos y comisiones', lambda c: 'descuentos' in c or 'comisiones_' in c),
    ('Tarjetas (resumen)', lambda c: 'tarjeta_visa' in c or 'tarjeta_master' in c),
    ('Cuentas y saldos', lambda c: any(s in c for s in ('cuenta_corriente', 'caja_ahorro',
                                                         'descubierto', 'cuentas_saldo',
                                                         'tarjeta_debito', 'autoservicio'))),
    ('Canales', lambda c: any(s in c for s in ('callcenter', 'homebanking', 'mobile',
                                                'ctrx_quarter'))),
    ('Movimientos', lambda c: True),   # forex, transferencias, cheques, cajeros, cajas
]


def familia(c):
    for nombre, regla in FAMILIAS:
        if regla(c):
            return nombre


def base_de(nombre):
    """Variable original de un nombre del 73: 'mpayroll_delta1' -> 'mpayroll'."""
    return re.sub(r'_(lag|delta)[12]$', '', nombre)


# ----------------------------------------------------------------------------------------------
# Partes 1 y 2: correlaciones e información mutua
# ----------------------------------------------------------------------------------------------
def bins_por_cuantil(x):
    """Corta en deciles; los empates (p. ej. muchos 0) caen en un solo bin; vacío = bin propio."""
    codigo = np.full(len(x), -1, dtype=np.int64)
    ok = ~np.isnan(x)
    if ok.sum() == 0:
        return codigo + 1
    cortes = np.unique(np.quantile(x[ok], np.linspace(0, 1, N_BINS + 1)[1:-1]))
    codigo[ok] = np.searchsorted(cortes, x[ok], side='right')
    return codigo + 1   # 0 = vacío


def entropia(cuentas):
    p = cuentas[cuentas > 0] / cuentas.sum()
    return -(p * np.log(p)).sum()


def nmi(a, b):
    """Información mutua normalizada: MI / raíz(H(a) H(b)), entre 0 (nada) y 1 (una determina la otra)."""
    na, nb = a.max() + 1, b.max() + 1
    tabla = np.bincount(a * nb + b, minlength=na * nb).astype(float)
    ha, hb = entropia(np.bincount(a).astype(float)), entropia(np.bincount(b).astype(float))
    if ha == 0 or hb == 0:
        return np.nan
    mi = ha + hb - entropia(tabla)
    return max(mi, 0) / np.sqrt(ha * hb)


def parte_correlaciones(muestra, columnas):
    print('Parte 1: Pearson y Spearman ...', flush=True)
    X = muestra[columnas].astype('float64')
    pearson = X.corr(method='pearson', min_periods=1000)
    spearman = X.rank().corr(method='pearson', min_periods=1000)   # Spearman = Pearson de los rangos

    print('Parte 2: información mutua normalizada ...', flush=True)
    codigos = {c: bins_por_cuantil(X[c].to_numpy()) for c in columnas}
    filas = []
    for a, b in combinations(columnas, 2):
        filas.append({
            'var_a': a, 'var_b': b, 'familia_a': familia(a), 'familia_b': familia(b),
            'pearson': pearson.at[a, b], 'spearman': spearman.at[a, b],
            'nmi': nmi(codigos[a], codigos[b]),
        })
    pares = pd.DataFrame(filas)
    pares['abs_spearman'] = pares['spearman'].abs()
    pares['misma_familia'] = pares['familia_a'] == pares['familia_b']
    pares['no_lineal'] = (pares['nmi'] >= UMBRAL_NMI_NO_LINEAL) & (pares['abs_spearman'] < 0.3)
    pares['nivel'] = np.select([pares['abs_spearman'] >= UMBRAL_FUERTE,
                                pares['abs_spearman'] >= UMBRAL_MEDIA],
                               ['fuerte', 'media'], 'débil')
    return pares, spearman


def resumen_familias(pares):
    """Por par de familias: cuántos pares, |Spearman| promedio y máximo, cuántos fuertes."""
    f = pares.copy()
    ab = np.sort(f[['familia_a', 'familia_b']].to_numpy(), axis=1)
    f['fam_1'], f['fam_2'] = ab[:, 0], ab[:, 1]
    g = f.groupby(['fam_1', 'fam_2']).agg(
        pares=('abs_spearman', 'size'), spearman_abs_medio=('abs_spearman', 'mean'),
        spearman_abs_max=('abs_spearman', 'max'), nmi_media=('nmi', 'mean'),
        fuertes=('nivel', lambda s: (s == 'fuerte').sum())).reset_index()
    return g.sort_values('spearman_abs_medio', ascending=False)


def heatmap(spearman, columnas, ruta):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    orden = sorted(columnas, key=lambda c: ([n for n, _ in FAMILIAS].index(familia(c)), c))
    M = spearman.loc[orden, orden].abs().to_numpy()
    fig, ax = plt.subplots(figsize=(16, 15), dpi=110)
    im = ax.imshow(M, cmap='Blues', vmin=0, vmax=1, interpolation='nearest')  # un solo tono: magnitud
    fams = [familia(c) for c in orden]
    inicios = [i for i in range(len(fams)) if i == 0 or fams[i] != fams[i - 1]]
    for i in inicios[1:]:
        ax.axhline(i - 0.5, color='#888888', lw=0.6)
        ax.axvline(i - 0.5, color='#888888', lw=0.6)
    medios = [(i + (inicios[k + 1] if k + 1 < len(inicios) else len(fams))) / 2 - 0.5
              for k, i in enumerate(inicios)]
    ax.set_yticks(medios, [fams[i] for i in inicios], fontsize=9)
    ax.set_xticks(medios, [fams[i] for i in inicios], fontsize=9, rotation=60, ha='right')
    ax.set_title('|Spearman| entre las 152 variables originales, ordenadas por familia '
                 '(201903–201906, muestra de 100.000 filas)', fontsize=11)
    fig.colorbar(im, ax=ax, fraction=0.03, label='|Spearman| (0 = nada, 1 = ordenan igual)')
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


# ----------------------------------------------------------------------------------------------
# Parte 3: pares que el 73 usa juntos en una misma rama
# ----------------------------------------------------------------------------------------------
def cargar_73():
    spec = importlib.util.spec_from_file_location('it073', AR / 'iteraciones' / '073' / 'script.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def parte_modelo(meses_df):
    it = cargar_73()
    hp = json.loads((AR / it.ARCHIVO_HIPERPARAMETROS).read_text())
    n_arboles = int(hp['best_iteration_interno'])
    X_tr, y_tr, w_tr = [], [], []
    for m in MESES_TRAIN:
        clase = meses_df[m]['clase_ternaria']
        X_tr.append(it.armar_variables(meses_df, m))
        y_tr.append(clase.isin(it.CLASES_POSITIVAS).astype('int8'))
        w_tr.append(np.where(clase.to_numpy() == 'BAJA+2', it.PESO_BAJA2, 1.0).astype(np.float32))
    X_tr = pd.concat(X_tr)
    nombres = list(X_tr.columns)
    dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                         weight=np.concatenate(w_tr), feature_name=nombres,
                         params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                         free_raw_data=True).construct()
    del X_tr

    filas_pares, importancias = [], []
    for s in SEMILLAS_MODELO:
        t0 = time.perf_counter()
        modelo = lgb.train(it.parametros_lgb(hp, s), dtrain, num_boost_round=n_arboles)
        print(f'  semilla {s}: {time.perf_counter() - t0:.0f} s', flush=True)
        imp = pd.DataFrame({'variable': nombres,
                            'ganancia': modelo.feature_importance('gain'),
                            'usos': modelo.feature_importance('split')})
        imp['base'] = imp['variable'].map(base_de)
        imp['semilla'] = s
        importancias.append(imp)
        arb = modelo.trees_to_dataframe()
        nodos = arb[arb['split_feature'].notna()]
        padres = nodos.set_index('node_index')[['split_feature']]
        hijos = nodos[nodos['parent_index'].isin(padres.index)]
        par = pd.DataFrame({
            'padre': padres.loc[hijos['parent_index'], 'split_feature'].to_numpy(),
            'hijo': hijos['split_feature'].to_numpy(),
            'ganancia_hijo': hijos['split_gain'].to_numpy(),
        })
        par['semilla'] = s
        filas_pares.append(par)
    pares = pd.concat(filas_pares, ignore_index=True)
    importancias = pd.concat(importancias, ignore_index=True)

    # Agrupar por variable original (lag y delta cuentan como su variable) y sin orden padre/hijo
    pares['base_padre'] = pares['padre'].map(base_de)
    pares['base_hijo'] = pares['hijo'].map(base_de)
    pares = pares[pares['base_padre'] != pares['base_hijo']].copy()   # x con su propio lag: es tiempo, va aparte
    ab = np.sort(pares[['base_padre', 'base_hijo']].to_numpy(), axis=1)
    pares['var_a'], pares['var_b'] = ab[:, 0], ab[:, 1]
    pares['versiones'] = pares['padre'].str.replace(r'^.*?(_(lag|delta)[12])?$', r'\1', regex=True) \
        .replace('', 'actual') + ' / ' + \
        pares['hijo'].str.replace(r'^.*?(_(lag|delta)[12])?$', r'\1', regex=True).replace('', 'actual')

    g = pares.groupby(['var_a', 'var_b']).agg(
        veces=('ganancia_hijo', 'size'), ganancia=('ganancia_hijo', 'sum'),
        semillas=('semilla', 'nunique'),
        version_mas_comun=('versiones', lambda s: s.value_counts().index[0])).reset_index()
    # Esperado si el hijo se eligiera sin mirar al padre: proporcional a cuánto se usa cada variable
    usos = pd.concat([pares['base_padre'], pares['base_hijo']]).value_counts()
    total = len(pares)
    p = usos / usos.sum()
    g['esperado'] = [2 * total * p[a] * p[b] for a, b in zip(g['var_a'], g['var_b'])]
    g['lift'] = g['veces'] / g['esperado']
    g['familia_a'] = g['var_a'].map(familia)
    g['familia_b'] = g['var_b'].map(familia)
    g = g[g['veces'] >= MIN_PARES_MODELO].sort_values('ganancia', ascending=False)

    imp_base = importancias.groupby('base').agg(ganancia=('ganancia', 'sum'), usos=('usos', 'sum')) \
        .sort_values('ganancia', ascending=False)
    imp_base['ganancia_pct'] = 100 * imp_base['ganancia'] / imp_base['ganancia'].sum()

    # Estabilidad entre semillas: ¿los mismos pares arriba con cada semilla?
    por_semilla = pares.groupby(['semilla', 'var_a', 'var_b'])['ganancia_hijo'].sum().unstack(0).fillna(0)
    estabilidad = por_semilla.rank().corr().to_numpy()[np.triu_indices(len(SEMILLAS_MODELO), 1)]
    return g, imp_base, float(np.mean(estabilidad))


# ----------------------------------------------------------------------------------------------
# Parte 4: contexto con el target
# ----------------------------------------------------------------------------------------------
def auc_sin_direccion(y, x):
    """AUC de una variable sola; vacío = valor más bajo. Se reporta max(AUC, 1 - AUC)."""
    # sklearn no acepta -inf: el vacío va un escalón por debajo del mínimo observado
    ok = ~np.isnan(x)
    if ok.sum() == 0:
        return np.nan
    x = np.where(ok, x, np.nanmin(x) - 1)
    if np.unique(x).size < 2:
        return np.nan
    a = roc_auc_score(y, x)
    return max(a, 1 - a)


def cociente(a, b):
    return np.where(np.abs(b) > 0, a / np.where(np.abs(b) > 0, b, 1), np.nan)


COMBINACIONES_EJEMPLO = {   # solo ejemplos de negocio para mostrar cómo se lee; KSZ elige las suyas
    'Visa: consumo / límite de compra': lambda d: cociente(d['Visa_mconsumospesos'], d['Visa_mlimitecompra']),
    'Visa: saldo / límite de compra': lambda d: cociente(d['Visa_msaldototal'], d['Visa_mlimitecompra']),
    'Visa: pagado / saldo': lambda d: cociente(d['Visa_mpagado'], d['Visa_msaldototal']),
    'Saldo en cuentas / sueldo': lambda d: cociente(d['mcuentas_saldo'], d['mpayroll'] + d['mpayroll2']),
    'Débitos / créditos (transferencias)': lambda d: cociente(d['mtransferencias_emitidas'],
                                                              d['mtransferencias_recibidas']),
    'Ticket promedio Visa (monto / transacciones)': lambda d: cociente(d['mtarjeta_visa_consumo'],
                                                                       d['ctarjeta_visa_transacciones']),
    'Rentabilidad / productos': lambda d: cociente(d['mrentabilidad'], d['cproductos']),
}
PARTES = {
    'Visa: consumo / límite de compra': ['Visa_mconsumospesos', 'Visa_mlimitecompra'],
    'Visa: saldo / límite de compra': ['Visa_msaldototal', 'Visa_mlimitecompra'],
    'Visa: pagado / saldo': ['Visa_mpagado', 'Visa_msaldototal'],
    'Saldo en cuentas / sueldo': ['mcuentas_saldo', 'mpayroll'],
    'Débitos / créditos (transferencias)': ['mtransferencias_emitidas', 'mtransferencias_recibidas'],
    'Ticket promedio Visa (monto / transacciones)': ['mtarjeta_visa_consumo', 'ctarjeta_visa_transacciones'],
    'Rentabilidad / productos': ['mrentabilidad', 'cproductos'],
}


def parte_target(train, columnas):
    y = train['clase_ternaria'].isin(['BAJA+1', 'BAJA+2']).astype(int).to_numpy()
    uni = pd.DataFrame({'variable': columnas,
                        'familia': [familia(c) for c in columnas],
                        'auc': [auc_sin_direccion(y, train[c].to_numpy('float64')) for c in columnas]})
    uni = uni.sort_values('auc', ascending=False)
    auc = dict(zip(uni['variable'], uni['auc']))
    comb = []
    for nombre, f in COMBINACIONES_EJEMPLO.items():
        partes = PARTES[nombre]
        comb.append({'combinacion': nombre,
                     'auc_combinacion': auc_sin_direccion(y, f(train).astype('float64')),
                     'auc_mejor_parte': max(auc[p] for p in partes),
                     'partes': ' , '.join(partes)})
    return uni, pd.DataFrame(comb)


# ----------------------------------------------------------------------------------------------
def main():
    t_inicio = time.perf_counter()
    SALIDA.mkdir(parents=True, exist_ok=True)
    meses_df = {m: pd.read_parquet(DATOS / f'{m}.parquet').set_index('numero_de_cliente')
                for m in MESES_HISTORIA + MESES_TRAIN}
    columnas = [c for c in meses_df[201903].columns if c not in NO_VARIABLES]
    train = pd.concat([meses_df[m] for m in MESES_TRAIN])
    assert set(train['foto_mes'].unique()) == set(MESES_TRAIN)   # control: ningún mes de validación
    muestra = train.sample(n=N_MUESTRA, random_state=SEMILLA_MUESTRA)

    if '--solo-target' in sys.argv:   # partes 1 a 3 ya guardadas: rehace solo la 4
        uni, comb = parte_target(train, columnas)
        uni.to_csv(SALIDA / 'auc_univariado.csv', index=False)
        comb.to_csv(SALIDA / 'combinaciones_ejemplo.csv', index=False)
        print(comb.to_string(index=False))
        return

    pares, spearman = parte_correlaciones(muestra, columnas)
    pares.to_csv(SALIDA / 'pares_correlacion.csv', index=False)
    resumen_familias(pares).to_csv(SALIDA / 'resumen_familias.csv', index=False)
    heatmap(spearman, columnas, SALIDA / 'mapa_spearman.png')

    print('Parte 3: pares en las ramas del 73 (3 semillas) ...', flush=True)
    pares_mod, imp_base, estab = parte_modelo(meses_df)
    pares_mod.to_csv(SALIDA / 'pares_modelo73.csv', index=False)
    imp_base.to_csv(SALIDA / 'importancia_por_variable73.csv')

    print('Parte 4: contexto con el target ...', flush=True)
    uni, comb = parte_target(train, columnas)
    uni.to_csv(SALIDA / 'auc_univariado.csv', index=False)
    comb.to_csv(SALIDA / 'combinaciones_ejemplo.csv', index=False)

    resumen = {'filas_train': len(train), 'filas_muestra': N_MUESTRA, 'variables': len(columnas),
               'pares': len(pares), 'fuertes': int((pares['nivel'] == 'fuerte').sum()),
               'medios': int((pares['nivel'] == 'media').sum()), 'no_lineales': int(pares['no_lineal'].sum()),
               'estabilidad_pares_modelo_entre_semillas_spearman': round(estab, 3),
               'minutos': round((time.perf_counter() - t_inicio) / 60, 1)}
    (SALIDA / 'resumen.json').write_text(json.dumps(resumen, indent=2, ensure_ascii=False))
    print(json.dumps(resumen, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
