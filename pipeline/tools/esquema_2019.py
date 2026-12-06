"""Arma config/esquema_2019.json: el esquema congelado contra el que se controla cada archivo que llega.

    python tools/esquema_2019.py --fuente <competencia_02_crudo.csv o .csv.gz>

Se corre UNA sola vez (el resultado va a git). Guarda:
  - columns: las columnas del crudo, en su orden, con su tipo en el pipeline:
      numero_de_cliente BIGINT, foto_mes INTEGER, todas las demás DOUBLE.
    Todas las variables como DOUBLE (decimal) a propósito: si un mes de 2020 trae un decimal en una columna que
    en 2019 era entera, con un tipo entero se perdería el valor (quedaría vacío). LightGBM usa float32 igual.
  - money: la lista FIJA de montos (columnas que empiezan con m, Visa_m o Master_m en 2019: 73). Antes se
    reconocían por el prefijo en cada mes, y una columna nueva con ese nombre habría entrado sola como monto.

Solo lee el encabezado del archivo: tarda menos de un segundo.
"""
import argparse
import csv
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = {'numero_de_cliente': 'BIGINT', 'foto_mes': 'INTEGER'}
DROP = {'clase_ternaria'}


def is_money(name: str) -> bool:
    return name.startswith('m') or name.startswith(('Visa_m', 'Master_m'))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--fuente', required=True, help='archivo crudo de la competencia (.csv o .csv.gz)')
    p.add_argument('--salida', default=str(ROOT / 'config' / 'esquema_2019.json'))
    a = p.parse_args(argv)
    src = Path(a.fuente)
    opener = gzip.open if src.suffix == '.gz' else open
    with opener(src, 'rt', encoding='utf-8', newline='') as f:
        header = next(csv.reader(f))
    header = [h.strip().strip('"') for h in header]
    for k in KEYS:
        if k not in header:
            raise SystemExit(f'El archivo no tiene la columna clave {k}')
    names = [h for h in header if h not in DROP]
    columns = [{'name': n, 'type': KEYS.get(n, 'DOUBLE')} for n in names]
    money = [n for n in names if n not in KEYS and is_money(n)]
    out = {'source': src.name, 'columns': columns, 'money': money,
           'note': 'Generado por tools/esquema_2019.py. Variables como DOUBLE; montos = lista fija de 2019.'}
    Path(a.salida).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'{a.salida}: {len(columns)} columnas ({len(columns) - 2} variables), {len(money)} montos')


if __name__ == '__main__':
    main()
