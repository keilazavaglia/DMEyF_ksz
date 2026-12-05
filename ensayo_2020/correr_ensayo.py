"""Ensayo estricto 2020: simula la clase del examen, un mes por vuelta.

Todavía no existe el pipeline de la entrega, así que este script hace de "pipeline mínimo del ensayo":
la lógica de modelos NO se reescribe, se importa de los scripts del auto-research:
  - principal : MODELO 4m (desde el 05/12/2026): variables, parámetros de LightGBM y peso 2 para BAJA+2 de
                iteraciones/073/script.py, con los hiperparámetros de optuna_4meses/hiperparametros.json
                (275 árboles). --principal 073 usa los de la iteración 7 (400 árboles); 069, la 69.
  - sombra    : baseline_ksz.py (iteración 0) + corrección por inflación (a) de inflacion/a_mediana/script.py
                (cada monto dividido por la mediana de esa variable en su mes).
Las dos usan las mismas N semillas (100, 101, ...).

Qué pasa en cada vuelta (mes m que "llega"):
  [reloj] 1. Se copia pendientes/<m>.csv a input/  (como en clase).
          2. El pipeline lee los archivos nuevos de input/ (cada uno una sola vez) y los guarda en historia/.
          3. Calcula la clase por presencia con lo que ya recibió: ahora se conoce la de m-2.
          4. Mide la lista que cada estrategia mandó para m-2 (ganancia, precisión, recall...).
          5. Reentrena cada estrategia con m-5 .. m-2 (ventana de 4 meses) y predice m.
          6. Corte de envíos: el N óptimo de la última lista medida de esa estrategia (5.000 al principio).
          7. Escribe output/churn_<m>.csv (solo la principal decide 'enviar') y actualiza el reporte.
  [fin reloj]
  Fuera del reloj: verificar.py controla el formato y que la ganancia medida coincida con el ORÁCULO.

Uso (desde py/ensayo_2020):
  ../.venv/Scripts/python.exe -u correr_ensayo.py --reiniciar            (deja el estado como antes de 202001)
  ../.venv/Scripts/python.exe -u correr_ensayo.py --meses 202001 202002 ... --semillas 20
"""
import argparse
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent                       # py/ensayo_2020
AUTO = AQUI.parent / 'auto_research'
DATOS = Path('C:/Users/keila/datos/ensayo_2020')
sys.path.insert(0, str(AQUI))
import verificar                                              # noqa: E402
import rotas as rotas_mod                                     # noqa: E402  detector de perfil + R1 (03/12)

N_INICIAL = 5000            # envíos hasta tener una lista medida (corte de 201910 en el auto-research)
VENTANA = 4                 # meses de entrenamiento


def cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


prep = cargar('preparar_datos', AUTO / 'preparar_datos.py')            # calcular_clase (presencia)
inflacion = cargar('inflacion_a', AUTO / 'inflacion' / 'a_mediana' / 'script.py')   # transformar_montos


def estrategias(principal):
    """Cada estrategia: módulo con armar_variables/parametros_lgb, hiperparámetros, árboles y pesos."""
    if principal == '4m':
        # MODELO 4m (decisión de KSZ, 05/12/2026): la misma receta del 73 (variables, peso 2, US r = 0,1,
        # parametros_lgb) con los hiperparámetros buscados con 4 meses sobre 73 + R1
        # (auto_research/optuna_4meses: 163 hojas, min_data_in_leaf 183, lr 0,0227, 275 árboles).
        # Empató con el 73 en el juez (−0,55 M) y se adopta por coherencia.
        mod_p = cargar('it073', AUTO / 'iteraciones' / '073' / 'script.py')
        hp_p = json.loads((AUTO / 'optuna_4meses' / 'hiperparametros.json').read_text())
        arboles_p = int(hp_p['arboles'])                         # 275
    elif principal == '073':
        mod_p = cargar('it073', AUTO / 'iteraciones' / '073' / 'script.py')
        hp_p = json.loads((AUTO / mod_p.ARCHIVO_HIPERPARAMETROS).read_text())
        arboles_p = int(hp_p['best_iteration_interno'])          # como en la 73: 400
    else:
        mod_p = cargar('it069', AUTO / 'iteraciones' / '069' / 'script.py')
        hp_p = json.loads((AUTO / mod_p.ARCHIVO_HIPERPARAMETROS).read_text())
        arboles_p = int(hp_p['num_arboles'])                     # como en la 69: 568
    mod_s = cargar('base', AUTO / 'baseline_ksz.py')
    hp_s = json.loads((AUTO / mod_s.ARCHIVO_HIPERPARAMETROS).read_text())
    return {
        'principal': {'mod': mod_p, 'hp': hp_p, 'arboles': arboles_p,
                      'peso_baja2': getattr(mod_p, 'PESO_BAJA2', 1.0), 'inflacion': False,
                      'descripcion': f'iteración {principal}'},
        'sombra': {'mod': mod_s, 'hp': hp_s, 'arboles': int(hp_s['num_arboles']),
                   'peso_baja2': 1.0, 'inflacion': True,
                   'descripcion': 'baseline (iteración 0) + montos / mediana del mes'},
    }


def mes_mas(m, k):
    i = (m // 100) * 12 + m % 100 - 1 + k
    return (i // 12) * 100 + i % 12 + 1


# ------------------------------------------------------------------------------------------------
# El "pipeline": todo lo que pasa entre que llega el archivo y que están la salida y el reporte
# ------------------------------------------------------------------------------------------------
class Pipeline:
    def __init__(self, carpeta, semillas, principal, modo_rotas='r1'):
        self.c = carpeta
        # 'r1' (decidido por KSZ el 03/12/2026): detector de perfil + reparar con el mes anterior.
        # 'ninguna': como el ensayo congelado de 2020 (solo se avisa, con el detector viejo).
        self.modo_rotas = modo_rotas
        self.rotas_todas = {}
        self.reparadas = {}
        self.semillas = [100 + i for i in range(semillas)]
        self.estr = estrategias(principal)
        for sub in ('input', 'output', 'historia', 'listas'):
            (self.c / sub).mkdir(parents=True, exist_ok=True)
        self.procesados_txt = self.c / 'procesados.txt'
        self.reporte = AQUI / 'resultados' / f'reporte_{carpeta.name}.csv'
        self.reporte.parent.mkdir(exist_ok=True)

    def procesados(self):
        return set(self.procesados_txt.read_text().split()) if self.procesados_txt.exists() else set()

    def leer_input(self):
        """Lee los archivos nuevos de input/ (cada uno UNA sola vez) y los guarda en historia/."""
        nuevos = []
        ya = self.procesados()
        for ruta in sorted((self.c / 'input').glob('*.csv')):
            if ruta.stem in ya:
                print(f'  {ruta.name} ya fue procesado: se ignora', flush=True)
                continue
            df = pd.read_csv(ruta)
            # numero_de_cliente puede venir como '4.8e+07' (pasa en el crudo): se pasa a entero con control.
            ids = df['numero_de_cliente']
            if ids.isna().any() or (ids % 1 != 0).any():
                raise SystemExit(f'{ruta.name}: numero_de_cliente vacío o con decimales')
            df['numero_de_cliente'] = ids.astype('int64')
            df.to_parquet(self.c / 'historia' / f'{ruta.stem}.parquet', index=False)
            with open(self.procesados_txt, 'a') as f:
                f.write(ruta.stem + '\n')
            nuevos.append(int(ruta.stem))
        return nuevos

    def meses_historia(self):
        return sorted(int(p.stem) for p in (self.c / 'historia').glob('*.parquet'))

    def clases(self):
        """Clase por presencia de todos los meses que ya tienen m+1 y m+2 en la historia."""
        pres = pd.concat([pd.read_parquet(self.c / 'historia' / f'{m}.parquet',
                                          columns=['numero_de_cliente', 'foto_mes'])
                          for m in self.meses_historia()])
        pres['clase_ternaria'] = prep.calcular_clase(pres)
        return pres.dropna(subset=['clase_ternaria'])

    def variables_rotas(self, m):
        """Variables rotas de m para el reporte. Con modo 'r1' usa el detector de perfil (y guarda las rotas
        de todos los meses de la historia en self.rotas_todas, para repararlas al entrenar). Con 'ninguna',
        el detector viejo: todas en 0 o vacías en m y en m-1 no."""
        if self.modo_rotas == 'r1':
            self.rotas_todas = rotas_mod.detectar(self.c / 'historia', self.meses_historia(), self.c / 'fracciones')
            return self.rotas_todas.get(m, [])
        ant = mes_mas(m, -1)
        if ant not in self.meses_historia():
            return []
        a = pd.read_parquet(self.c / 'historia' / f'{m}.parquet')
        b = pd.read_parquet(self.c / 'historia' / f'{ant}.parquet')
        muerta = lambda s: s.fillna(0).eq(0).all()               # noqa: E731
        return [c for c in a.columns if c not in ('numero_de_cliente', 'foto_mes')
                and c in b.columns and muerta(a[c]) and not muerta(b[c])]

    def entrenar_y_predecir(self, nombre, m, clases):
        e = self.estr[nombre]
        mod = e['mod']
        train = [mes_mas(m, -k) for k in range(VENTANA + 1, 1, -1)]          # m-5 .. m-2
        historia = set(self.meses_historia())
        necesarios = sorted({mes_mas(x, -k) for x in train + [m]
                             for k in range(max(mod.LAGS + mod.DELTAS) + 1)} & historia)
        if self.modo_rotas == 'r1':     # meses previos que hagan falta para copiar una rota encadenada
            necesarios = sorted(set(necesarios) | set(rotas_mod.meses_extra_para_encadenar(
                necesarios, self.rotas_todas, historia)))
        meses_df = {x: pd.read_parquet(self.c / 'historia' / f'{x}.parquet').set_index('numero_de_cliente')
                    for x in necesarios}
        if self.modo_rotas == 'r1':     # R1 antes de lags, deltas y de dividir por la mediana (en memoria)
            self.reparadas[nombre] = rotas_mod.reparar_r1(meses_df, self.rotas_todas)
        if e['inflacion']:
            for x, df in meses_df.items():
                inflacion.transformar_montos(df, x)
        X_tr, y_tr, w_tr = [], [], []
        for x in train:
            cl = clases[clases['foto_mes'] == x].set_index('numero_de_cliente')['clase_ternaria']
            X = mod.armar_variables(meses_df, x)
            cl = cl.reindex(X.index)
            if cl.isna().any():
                raise SystemExit(f'{nombre}: el mes de train {x} tiene clientes sin clase')
            X_tr.append(X)
            y_tr.append(cl.isin(mod.CLASES_POSITIVAS).astype('int8'))
            w_tr.append(np.where(cl.to_numpy() == 'BAJA+2', e['peso_baja2'], 1.0).astype(np.float32))
        X_tr = pd.concat(X_tr)
        nombres = list(X_tr.columns)
        dtrain = lgb.Dataset(X_tr.to_numpy(np.float32), label=pd.concat(y_tr).to_numpy(),
                             weight=np.concatenate(w_tr), feature_name=nombres,
                             params={'max_bin': 255, 'feature_pre_filter': False, 'verbosity': -1},
                             free_raw_data=True).construct()
        del X_tr
        X_m_df = mod.armar_variables(meses_df, m)
        ids = X_m_df.index
        X_m = X_m_df[nombres].to_numpy(np.float32)
        del X_m_df
        pred = np.zeros(len(X_m))
        for s in self.semillas:
            modelo = lgb.train(mod.parametros_lgb(e['hp'], s), dtrain, num_boost_round=e['arboles'])
            pred += modelo.predict(X_m) / len(self.semillas)
        return pd.DataFrame({'numero_de_cliente': ids, 'probabilidad': pred})

    def n_envios(self, nombre):
        """N óptimo de la última lista medida de esta estrategia; N_INICIAL si todavía no hay."""
        if self.reporte.exists():
            r = pd.read_csv(self.reporte)
            if 'n_optimo' not in r.columns:
                return N_INICIAL
            r = r[(r['estrategia'] == nombre) & r['n_optimo'].notna()]
            if len(r):
                return int(r.iloc[-1]['n_optimo'])
        return N_INICIAL

    def procesar(self, t0):
        """Una vuelta completa a partir de lo que haya en input/. Devuelve las filas del reporte."""
        tiempos = {}
        t = time.perf_counter()
        nuevos = self.leer_input()
        tiempos['leer'] = time.perf_counter() - t
        if not nuevos:
            return []
        m = max(nuevos)
        t = time.perf_counter()
        clases = self.clases()
        rotas = self.variables_rotas(m)
        tiempos['clase_y_controles'] = time.perf_counter() - t

        filas = []
        medido = mes_mas(m, -2)
        for nombre in self.estr:
            fila = {'mes_llega': m, 'estrategia': nombre, 'descripcion': self.estr[nombre]['descripcion'],
                    'semillas': len(self.semillas), 'mes_medido': medido}
            lista = self.c / 'listas' / f'{nombre}_{medido}.csv'
            cl_med = clases[clases['foto_mes'] == medido][['numero_de_cliente', 'clase_ternaria']]
            if lista.exists() and len(cl_med):
                fila.update(verificar.medir(pd.read_csv(lista), cl_med))
            t = time.perf_counter()
            pred = self.entrenar_y_predecir(nombre, m, clases)
            tiempos[f'entrenar_{nombre}'] = time.perf_counter() - t
            n = self.n_envios(nombre) if 'n_optimo' not in fila else fila['n_optimo']
            orden = pred['probabilidad'].rank(ascending=False, method='first')
            pred['enviar'] = (orden <= n).astype(int)
            pred.to_csv(lista.parent / f'{nombre}_{m}.csv', index=False)
            fila['envios_mes_nuevo'] = n
            filas.append(fila)
            if nombre == 'principal':
                pred.to_csv(self.c / 'output' / f'churn_{m}.csv', index=False)

        tiempos['total'] = time.perf_counter() - t0
        for fila in filas:
            fila['variables_rotas'] = ';'.join(rotas)
            # Qué se reparó al entrenar y predecir (mes:variable), incluidas las de meses de train y lags.
            hecho = self.reparadas.get(fila['estrategia'], {})
            fila['variables_reparadas'] = ';'.join(f'{x}:{v}' for x in sorted(hecho) for v in hecho[x])
            fila.update({f'seg_{k}': round(v, 1) for k, v in tiempos.items()})
            fila['dentro_de_15_min'] = tiempos['total'] <= 900
        # Se reescribe entero (las primeras vueltas no tienen columnas de medición).
        r = pd.DataFrame(filas)
        if self.reporte.exists():
            r = pd.concat([pd.read_csv(self.reporte), r], ignore_index=True)
        r.to_csv(self.reporte, index=False)
        return filas


# ------------------------------------------------------------------------------------------------
# El ensayo: copia los meses de a uno, cronometra y verifica contra el oráculo
# ------------------------------------------------------------------------------------------------
def reiniciar(carpeta):
    if carpeta.exists():
        shutil.rmtree(carpeta)
    (carpeta / 'historia').mkdir(parents=True)
    for p in (DATOS / 'historia_2019').glob('*.parquet'):
        shutil.copy(p, carpeta / 'historia' / p.name)
    reporte = AQUI / 'resultados' / f'reporte_{carpeta.name}.csv'
    if reporte.exists():
        reporte.unlink()
    print(f'Estado reiniciado en {carpeta}: historia 201901-201912, sin procesados.')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--meses', nargs='*', type=int, default=[])
    p.add_argument('--semillas', type=int, default=20)
    p.add_argument('--principal', choices=['4m', '073', '069'], default='4m',
                   help="4m = vigente desde el 05/12/2026; 073 = el anterior (referencia)")
    p.add_argument('--estado', default='pipeline', help='subcarpeta de estado en DATOS (prueba: otra)')
    p.add_argument('--reiniciar', action='store_true')
    p.add_argument('--rotas', choices=['r1', 'ninguna'], default='r1',
                   help="r1: reparar rotas con el mes anterior (03/12/2026); ninguna: como el ensayo congelado")
    a = p.parse_args()
    carpeta = DATOS / a.estado
    if a.reiniciar:
        reiniciar(carpeta)
    pipe = Pipeline(carpeta, a.semillas, a.principal, a.rotas)
    for m in a.meses:
        print(f'=== Llega {m} ===', flush=True)
        t0 = time.perf_counter()
        shutil.copy(DATOS / 'pendientes' / f'{m}.csv', carpeta / 'input' / f'{m}.csv')
        filas = pipe.procesar(t0)
        if not filas:
            print('  nada nuevo para procesar')
            continue
        # Fuera del reloj: controles con el oráculo.
        salida = pd.read_csv(carpeta / 'output' / f'churn_{m}.csv')
        orac_m = pd.read_parquet(DATOS / 'oraculo' / f'clase_{m}.parquet')
        problemas = verificar.controlar_formato(salida, orac_m['numero_de_cliente'])
        control = {'mes': m, 'segundos': filas[0]['seg_total'], 'problemas_formato': problemas}
        medido = mes_mas(m, -2)
        for fila in filas:
            if 'ganancia_real' in fila:
                orac = pd.read_parquet(DATOS / 'oraculo' / f'clase_{medido}.parquet')
                lista = pd.read_csv(carpeta / 'listas' / f"{fila['estrategia']}_{medido}.csv")
                g = verificar.medir(lista, orac)['ganancia_real']
                control[f"{fila['estrategia']}_coincide_oraculo"] = g == fila['ganancia_real']
                control[f"{fila['estrategia']}_ganancia_{medido}"] = fila['ganancia_real']
        print(json.dumps(control, ensure_ascii=False), flush=True)
        with open(AQUI / 'resultados' / f'controles_{carpeta.name}.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps(control, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
