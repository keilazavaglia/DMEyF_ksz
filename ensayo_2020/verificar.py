"""Verificador independiente del ensayo 2020 (usa el ORÁCULO; el pipeline nunca lo lee).

Para una salida churn_<mes>.csv (numero_de_cliente, probabilidad, enviar) calcula, con la clase real:
  - ganancia real     : +1.072.500 por cada BAJA+2 con enviar = 1, -27.500 por cada otro enviado
  - ganancia máxima   : la mejor ganancia posible ordenando por probabilidad (mejor N de envíos)
  - N óptimo          : la cantidad de envíos que da esa ganancia máxima
  - precisión         : BAJA+2 entre los enviados
  - recall            : BAJA+2 enviados / total de BAJA+2 del mes
  - BAJA+1 enviados, cantidad de envíos y AUC (positivo = BAJA+2)
Y controla el formato de la salida (criterio A.3 del registro).

Uso:
  ../.venv/Scripts/python.exe verificar.py --salida <carpeta output> --mes 202003
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ORACULO = Path('C:/Users/keila/datos/ensayo_2020/oraculo')
GANANCIA_ACIERTO = 1_072_500
COSTO_ESTIMULO = 27_500


def controlar_formato(df, clientes_del_mes):
    """Devuelve la lista de problemas de formato (vacía = aprobado)."""
    problemas = []
    for col in ('numero_de_cliente', 'probabilidad', 'enviar'):
        if col not in df.columns:
            problemas.append(f'falta la columna {col}')
    if problemas:
        return problemas
    if df['numero_de_cliente'].duplicated().any():
        problemas.append('clientes repetidos')
    if set(df['numero_de_cliente']) != set(clientes_del_mes):
        problemas.append('los clientes no son exactamente los del mes')
    if df[['probabilidad', 'enviar']].isna().any().any():
        problemas.append('hay vacíos en probabilidad o enviar')
    if not df['probabilidad'].between(0, 1).all():
        problemas.append('probabilidad fuera de [0, 1]')
    if not df['enviar'].isin([0, 1]).all():
        problemas.append('enviar no es 0/1')
    return problemas


def medir(df, clase):
    """Métricas de una lista contra la clase real. df: numero_de_cliente, probabilidad, enviar."""
    d = df.merge(clase, on='numero_de_cliente', how='left')
    es_b2 = (d['clase_ternaria'] == 'BAJA+2').to_numpy()
    enviado = d['enviar'].to_numpy() == 1
    ganancia_real = int(es_b2[enviado].sum() * GANANCIA_ACIERTO - (~es_b2[enviado]).sum() * COSTO_ESTIMULO)

    # Curva de ganancia ordenando por probabilidad (de mayor a menor).
    orden = np.argsort(-d['probabilidad'].to_numpy(), kind='stable')
    curva = np.cumsum(np.where(es_b2[orden], GANANCIA_ACIERTO, -COSTO_ESTIMULO))
    n_optimo = int(np.argmax(curva) + 1)

    # AUC por rangos (Mann-Whitney), sin depender de sklearn.
    rangos = pd.Series(d['probabilidad'].to_numpy()).rank().to_numpy()
    n_pos, n_neg = es_b2.sum(), (~es_b2).sum()
    auc = (rangos[es_b2].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)

    return {
        'envios': int(enviado.sum()),
        'ganancia_real': ganancia_real,
        'ganancia_maxima': int(curva.max()),
        'n_optimo': n_optimo,
        'real_sobre_maxima': round(ganancia_real / curva.max(), 4) if curva.max() > 0 else None,
        'precision_baja2': round(es_b2[enviado].mean(), 4) if enviado.any() else None,
        'recall_baja2': round(es_b2[enviado].sum() / n_pos, 4),
        'baja1_enviados': int((d['clase_ternaria'].to_numpy() == 'BAJA+1')[enviado].sum()),
        'baja2_del_mes': int(n_pos),
        'auc_baja2': round(float(auc), 6),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--salida', required=True, help='carpeta donde está churn_<mes>.csv')
    p.add_argument('--mes', type=int, required=True)
    a = p.parse_args()
    clase = pd.read_parquet(ORACULO / f'clase_{a.mes}.parquet')
    df = pd.read_csv(Path(a.salida) / f'churn_{a.mes}.csv')
    resultado = {'mes': a.mes, 'problemas_formato': controlar_formato(df, clase['numero_de_cliente'])}
    resultado.update(medir(df, clase))
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
