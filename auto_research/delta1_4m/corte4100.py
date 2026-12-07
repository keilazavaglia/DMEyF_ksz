"""Δ de ganancia a corte fijo 4.100 (el vigente del pipeline) con las predicciones ya guardadas, sin reentrenar.

Pedido de KSZ (07/12): la columna "a 3.900" del resultado usaba el corte viejo. La decisión de la prueba no cambia
(se juzga por meseta); esto es un dato extra para la defensa. También recalcula 3.900 como control (tiene que dar
lo mismo que resultado.json).

Uso (desde py):  .venv/Scripts/python.exe auto_research/delta1_4m/corte4100.py
"""
import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('delta1', AQUI / 'correr.py')
d1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d1)
rc = d1.rc
ts, o4 = rc.ts, rc.o4


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    clases = rc.ri.clases_2019()
    pn, pr = o4.pred_de(d1.SALIDA / d1.VARIANTE), o4.pred_de(rc.REFERENCIA)
    salida = {}
    for corte in (3900, 4100):
        ts.CORTE = corte
        fila = {}
        for m in ts.MESES:
            c = clases[clases.foto_mes == m][['numero_de_cliente', 'clase_ternaria']]
            gn, gr = ts.gan_corte(pn(m), c), ts.gan_corte(pr(m), c)
            fila[str(m)] = {'nuevo': gn, 'ref': gr, 'delta': gn - gr}
        fila['delta_media'] = sum(fila[str(m)]['delta'] for m in ts.MESES) / len(ts.MESES)
        salida[str(corte)] = fila
        print(corte, ' | '.join(f'{m}: {fila[str(m)]["delta"] / 1e6:+.2f} M' for m in ts.MESES),
              f'| media {fila["delta_media"] / 1e6:+.2f} M', flush=True)
    (AQUI / 'resultado_corte4100.json').write_text(json.dumps(salida, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
