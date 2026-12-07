"""Rotura del 50 % en las 43 variables de junio 2020, inducida en jul/ago/sep 2019: ¿conviene la regla de KSZ?
Plan y regla en plan.md (fijados antes de correr).

Regla de KSZ (07/12): solo variables que normalmente casi todos tienen con valor (>= 80 % de clientes con valor ≠ 0,
mediana 2019); se marca rota si ese % cae a menos del (1 - CAIDA) de lo normal; se reparan SOLO los clientes que
ese mes tienen 0 o vacío y el mes anterior tenían valor (toman el valor del mes anterior). Lo demás no se toca.

Patrones (ninguno toca el entrenamiento m-5..m-2): 'uno' = roto m; 'dos' = rotos m-1 y m (sorteo distinto cada mes).
Formas: 'cero' y 'vacio'. Arreglos: 'sin_arreglar' y 'regla_ksz'. Entrena el 4m una vez (10 semillas) y predice.

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/rotura_50_4m/correr.py
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
spec = importlib.util.spec_from_file_location('rechequeo_4m', RAIZ / 'rechequeo_4m' / 'correr.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
rp, mod, o4, ts = rc.rp, rc.mod, rc.o4, rc.ts

SALIDA = Path('C:/Users/keila/datos/rotura_50_4m')
FRACCION = 0.5          # parte de los clientes que se rompe
ELEGIBLE = 0.80         # cobertura normal mínima para que la regla mire la variable
CAIDA = 0.40            # rota si la cobertura cae a menos del 60 % de lo normal
VENTANA_NORMAL = 6      # lo normal = mediana de la cobertura de los 6 meses anteriores
FORMAS = ['cero', 'vacio']
PATRONES = ['uno', 'dos']
ARREGLOS = ['sin_arreglar', 'regla_ksz']


def cobertura(df, cols):
    return (df[cols].fillna(0) != 0).mean()


def romper(df, mes, variables, forma):
    df = df.copy()
    rotos = np.random.default_rng(mes).random(len(df)) < FRACCION
    for v in variables:
        col = df[v].astype('float64')
        col[rotos] = 0.0 if forma == 'cero' else np.nan
        df[v] = col
    return df


def regla_ksz(df, previo, normal, elegibles):
    """Repara en una copia: variables elegibles cuya cobertura cae bajo (1-CAIDA)*normal; solo clientes sin valor
    hoy y con valor el mes anterior. Devuelve (df, variables marcadas)."""
    df = df.copy()
    cob = cobertura(df, elegibles)
    marcadas = [v for v in elegibles if cob[v] < (1 - CAIDA) * normal[v]]
    for v in marcadas:
        hoy = df[v].astype('float64')
        ant = previo[v].reindex(df.index).astype('float64')
        sin_valor = hoy.fillna(0) == 0
        con_valor_antes = ant.fillna(0) != 0
        df[v] = hoy.where(~(sin_valor & con_valor_antes), ant)
    return df, marcadas


def guardar(carpeta, m, ids, preds):
    carpeta.mkdir(parents=True, exist_ok=True)
    np.save(carpeta / f'semillas_{m}.npy', np.array(preds))
    pd.Series(ids).to_csv(carpeta / f'clientes_{m}.csv', index=False)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rotas = {m: v for m, v in rp.detectar_rotas(201909).items() if v}
    variables = rp.detectar_rotas(202006)[202006]                  # solo los nombres (declarado en el plan)
    assert len(variables) == 43, len(variables)
    clases = rc.ri.clases_2019()

    # Cobertura mes a mes 2019 (sobre la historia con R1, como la ve el modelo) para "lo normal" y la elegibilidad
    cob = {}
    for m in range(201901, 201910):
        d = {m: pd.read_parquet(rp.HISTORIA / f'{m}.parquet').set_index('numero_de_cliente')}
        cob[m] = cobertura(d[m], variables)
    cob = pd.DataFrame(cob)
    elegibles = [v for v in variables if cob.loc[v, [201904, 201905, 201906, 201907, 201908, 201909]].median() >= ELEGIBLE]
    print(f'Elegibles para la regla ({len(elegibles)}):', ', '.join(elegibles), flush=True)

    def normal_de(mes):
        previos = [rp.mes_mas(mes, -k) for k in range(VENTANA_NORMAL, 0, -1)]
        return cob[[p for p in previos if p in cob.columns]].median(axis=1)

    versiones = ['sano'] + [f'{f}_{p}_{a}' for f in FORMAS for p in PATRONES for a in ARREGLOS]
    marcas = {}
    for ventana, (train, meses) in ts.VENTANAS.items():
        if all((SALIDA / v / f'semillas_{m}.npy').exists() for v in versiones for m in meses):
            print(f'{ventana}: ya predicho, se reutiliza', flush=True)
            continue
        t = time.perf_counter()
        X, y, w, nombres, _ = rc.leer('referencia', train, [], clases, rotas)
        ds = lgb.Dataset(X, label=y, weight=w, feature_name=nombres, params=o4.DSP, free_raw_data=True).construct()
        del X
        modelos = [lgb.train(mod.parametros_lgb(rc.HP, s), ds, num_boost_round=rc.ARBOLES) for s in ts.SEMILLAS]
        print(f'{ventana} ({train[0]}-{train[-1]}): {len(modelos)} semillas en {time.perf_counter() - t:.0f} s',
              flush=True)
        for m in meses:
            m1, m2 = rp.mes_mas(m, -1), rp.mes_mas(m, -2)
            # Arreglo tras el control fallido (07/12): se carga también m-3 para que R1 repare m-2 con su mes
            # anterior (201905 está roto y se repara con 201904), igual que en el 4m guardado.
            m3 = rp.mes_mas(m, -3)
            base = {x: pd.read_parquet(rp.HISTORIA / f'{x}.parquet').set_index('numero_de_cliente') for x in (m3, m2, m1, m)}
            rp.reparar(base, rotas, 'R1')
            del base[m3]
            for v in versiones:
                md = dict(base)
                if v != 'sano':
                    forma, patron, arreglo = v.split('_', 2)
                    rotos = [m1, m] if patron == 'dos' else [m]
                    for x in rotos:
                        md[x] = romper(md[x], x, variables, forma)
                    if arreglo == 'regla_ksz':
                        for x in rotos:                          # del más viejo al más nuevo (m usa m-1 ya reparado)
                            md[x], mk = regla_ksz(md[x], md[rp.mes_mas(x, -1)], normal_de(x), elegibles)
                            marcas[f'{v} {m} (mes roto {x})'] = mk
                Xm = mod.armar_variables(md, m)[nombres]
                guardar(SALIDA / v, m, Xm.index.to_numpy(), [mo.predict(Xm.to_numpy(np.float32)) for mo in modelos])
            print(f'  {m}: {len(versiones)} versiones predichas', flush=True)

    falta = {k: len(v) for k, v in marcas.items() if len(v) != len(elegibles)}
    print('Regla: marcó las', len(elegibles), 'elegibles en todos los meses rotos' if not falta else f'FALTAN: {falta}',
          flush=True)

    dif = 0.0
    for m in ts.MESES:
        ids_c, c = o4.leer_semillas(SALIDA / 'sano', m)
        ids_g, g = o4.leer_semillas(rc.REFERENCIA, m)
        assert (ids_c == ids_g).all(), f'{m}: clientes distintos'
        dif = max(dif, float(np.abs(c - g).max()))
    print(f'CONTROL sano vs 4m guardado (10 semillas): diferencia máxima {dif:.2e}', flush=True)
    if dif > 1e-9:
        raise SystemExit('El control no reproduce el 4m guardado: se frena antes de juzgar.')

    res = {'elegibles': elegibles, 'marcas': marcas}

    def fila(nombre, carpeta, ref):
        f = o4.informe(nombre, carpeta, ref, clases)
        por_mes = ', '.join(f'{f["delta_" + str(m)] / 1e6:+.1f}' for m in ts.MESES)
        print(f'{nombre}: {f["resultado"]} | Δ meseta media {f["delta_media"] / 1e6:+.2f} M ({por_mes}) | '
              f'Δ 3.900 {f["delta_3900_media"] / 1e6:+.2f} M | Δ top5k {f["delta_top5k_media"]:+.1f} | '
              f'Δ AUC {f["delta_auc_media"]:+.4f}', flush=True)
        return f
    for forma in FORMAS:
        for patron in PATRONES:
            sin = SALIDA / f'{forma}_{patron}_sin_arreglar'
            con = SALIDA / f'{forma}_{patron}_regla_ksz'
            res[f'{forma} {patron}: daño (sin_arreglar vs sano)'] = fila(f'{forma} {patron} sin_arreglar vs sano', sin, rc.REFERENCIA)
            res[f'{forma} {patron}: regla vs sin_arreglar'] = fila(f'{forma} {patron} regla_ksz vs sin_arreglar', con, sin)
            res[f'{forma} {patron}: regla vs sano'] = fila(f'{forma} {patron} regla_ksz vs sano', con, rc.REFERENCIA)
    (AQUI / 'resultado.json').write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding='utf-8')


if __name__ == '__main__':
    main()
