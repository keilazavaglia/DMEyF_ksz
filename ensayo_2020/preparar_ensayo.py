"""Prepara los datos del ENSAYO ESTRICTO 2020 (se corre UNA sola vez, antes de la primera vuelta).

Qué hace:
1. Lee el crudo por partes (pocos meses por pasada, para no ocupar mucha memoria mientras la PC entrena
   otras cosas) y escribe, FUERA de OneDrive (en C:/Users/keila/datos/ensayo_2020/):
     - historia_2019/<mes>.parquet  : 201901 a 201912, SIN clase. Es lo que el pipeline ya tiene antes
                                      de que llegue el primer archivo de 2020.
     - pendientes/<mes>.csv         : 202001 a 202009, SIN clase, con el formato de la cátedra
                                      (nombre <yyyymm>.csv, separador coma, con encabezado).
                                      Se copian de a uno a input/ durante el ensayo.
     - oraculo/clase_<mes>.parquet  : 201911 a 202009, numero_de_cliente + clase_ternaria por presencia.
                                      El pipeline NO lo lee; solo lo usa verificar.py para controlar
                                      que la ganancia que reporta el pipeline sea exacta.
2. La clase del oráculo se calcula por presencia con TODOS los meses hasta 202011 (para 202009 hace
   falta saber quién está en 202010 y 202011).

Reutiliza calcular_clase() de auto_research/preparar_datos.py. La lectura es la de leer_crudo() con un
arreglo: el crudo tiene un cliente por mes escrito como '4.8e+07' (ver leer_meses).

Uso (desde py/ensayo_2020):
  ../.venv/Scripts/python.exe preparar_ensayo.py
"""
import argparse
import importlib.util
from pathlib import Path

import pandas as pd
import pyarrow as pa

AQUI = Path(__file__).resolve().parent                     # py/ensayo_2020
PY = AQUI.parent                                           # py
CRUDO = Path('C:/Users/keila/datos/competencia_02_crudo.csv')
DESTINO = Path('C:/Users/keila/datos/ensayo_2020')         # fuera de OneDrive: son ~1-2 GB

MESES_2019 = [201900 + m for m in range(1, 13)]
MESES_PENDIENTES = [202000 + m for m in range(1, 10)]      # 202001 .. 202009
MESES_ORACULO = [201911, 201912] + MESES_PENDIENTES        # listas que se pueden medir
MESES_PRESENCIA = MESES_2019 + [202000 + m for m in range(1, 12)]   # hasta 202011

# Funciones del auto-research (mismo criterio de lectura y de clase que en 2019).
spec = importlib.util.spec_from_file_location('preparar_datos', PY / 'auto_research' / 'preparar_datos.py')
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--hilos', type=int, default=2, help='hilos de pyarrow (pocos: la PC está entrenando)')
    p.add_argument('--meses-por-pasada', type=int, default=4)
    p.add_argument('--solo-oraculo', action='store_true', help='no rehacer historia y pendientes')
    a = p.parse_args()
    pa.set_cpu_count(a.hilos)
    pa.set_io_thread_count(a.hilos)

    for sub in ('historia_2019', 'pendientes', 'oraculo'):
        (DESTINO / sub).mkdir(parents=True, exist_ok=True)

    # 1) Datos completos, de a pocos meses por pasada.
    meses_datos = [] if a.solo_oraculo else MESES_2019 + MESES_PENDIENTES
    for i in range(0, len(meses_datos), a.meses_por_pasada):
        grupo = meses_datos[i:i + a.meses_por_pasada]
        df = leer_meses(grupo)
        if 'clase_ternaria' in df.columns:
            df = df.drop(columns='clase_ternaria')          # el crudo no la trae, pero por las dudas
        for mes in grupo:
            parte = df[df['foto_mes'] == mes]
            if len(parte) == 0:
                raise SystemExit(f'El crudo no tiene filas de {mes}.')
            if mes in MESES_2019:
                parte.to_parquet(DESTINO / 'historia_2019' / f'{mes}.parquet', index=False)
            else:
                parte.to_csv(DESTINO / 'pendientes' / f'{mes}.csv', index=False)
            print(mes, f'{len(parte):,} clientes', flush=True)
        del df

    # 2) Oráculo: solo cliente y mes de 201901 a 202011 (liviano), clase por presencia.
    presencia = _leer_presencia(MESES_PRESENCIA)
    presencia['clase_ternaria'] = prep.calcular_clase(presencia)
    for mes in MESES_ORACULO:
        parte = presencia.loc[presencia['foto_mes'] == mes, ['numero_de_cliente', 'clase_ternaria']]
        if parte['clase_ternaria'].isna().any():
            raise SystemExit(f'El oráculo de {mes} tiene clientes sin clase.')
        parte.to_parquet(DESTINO / 'oraculo' / f'clase_{mes}.parquet', index=False)
        print('oráculo', mes, parte['clase_ternaria'].value_counts().to_dict(), flush=True)


def leer_meses(meses):
    """Lee del crudo los meses pedidos, todas las columnas.

    Igual que leer_crudo() del auto-research, con una diferencia: numero_de_cliente se lee como número
    decimal y después se pasa a entero. Motivo: en el crudo hay UN cliente por mes escrito en notación
    científica ('4.8e+07' = 48000000), y leerlo directamente como entero hace fallar la lectura.
    """
    import pyarrow.compute as pc
    import pyarrow.csv as pacsv
    import pyarrow.dataset as ds
    with open(CRUDO, encoding='utf-8') as f:
        columnas = f.readline().strip().replace('"', '').split(',')
    tipos = {c: pa.float64() for c in columnas}
    tipos['foto_mes'] = pa.int64()
    formato = ds.CsvFileFormat(convert_options=pacsv.ConvertOptions(
        column_types=tipos, null_values=['', 'NA', 'NaN', 'null'], strings_can_be_null=True))
    df = ds.dataset(CRUDO, format=formato).to_table(filter=pc.field('foto_mes').isin(meses)).to_pandas()
    return _cliente_entero(df)


def _cliente_entero(df):
    """Pasa numero_de_cliente a entero, controlando que no se pierda nada."""
    ids = df['numero_de_cliente']
    if ids.isna().any() or (ids % 1 != 0).any():
        raise SystemExit('Hay numero_de_cliente vacíos o con decimales en el crudo.')
    df['numero_de_cliente'] = ids.astype('int64')
    if df.duplicated(['numero_de_cliente', 'foto_mes']).any():
        raise SystemExit('Al pasar a entero quedaron clientes repetidos en un mes.')
    return df


def _leer_presencia(meses):
    """Lee solo numero_de_cliente y foto_mes del crudo (no hace falta el resto para la clase)."""
    import pyarrow.compute as pc
    import pyarrow.csv as pacsv
    import pyarrow.dataset as ds
    formato = ds.CsvFileFormat(convert_options=pacsv.ConvertOptions(
        column_types={'numero_de_cliente': pa.float64(), 'foto_mes': pa.int64()}))
    tabla = ds.dataset(CRUDO, format=formato).to_table(
        columns=['numero_de_cliente', 'foto_mes'], filter=pc.field('foto_mes').isin(meses))
    return _cliente_entero(tabla.to_pandas())


if __name__ == '__main__':
    main()
