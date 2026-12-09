"""Fase 2: prueba UNA hipótesis contra el vigente, en agosto y septiembre 2019 (regla de PROMPT.md).

Uso (desde py):  .venv/Scripts/python.exe -u auto_research/errores_autoresearch/probar.py H4_productos
El estado (qué es el vigente) está en estado.json; cada resultado se agrega a resultados.tsv y resultados.json.
Antes de correr, la hipótesis tiene que estar escrita en iteraciones.md (se verifica que figure su nombre).
"""
import json
import sys
import time
from datetime import datetime
from types import SimpleNamespace

import lightgbm as lgb
import numpy as np
import pandas as pd

import comun as c
import variantes as v

ESTADO = c.AQUI / 'estado.json'
RES_JSON = c.AQUI / 'resultados.json'
RES_TSV = c.AQUI / 'resultados.tsv'
ZONA, LISTA = 15_000, c.CORTE_LISTA
_OOF = {}


def estado():
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding='utf-8'))
    return {'vigente': 'base', 'componentes': [], 'carpeta': str(c.DATOS / 'base'), 'iteracion': 0}


def comps(nombres):
    return [REGISTRO[n] for n in nombres]


# ---------------------------------------------------------------- pesos con el OOF de la ventana (H2, H3)
def oof_rango(x, m):
    """Puesto (1 = más probable) de cada cliente del mes x según el OOF de la ventana que predice m."""
    o = _OOF[m]
    s = o[o.foto_mes == x].set_index('numero_de_cliente')['prob']
    return s.rank(ascending=False, method='first')


def peso_fp(cl, X, x, m):
    r = oof_rango(x, m).reindex(X.index)
    return np.where((cl.to_numpy() == 'CONTINUA') & (r.to_numpy() <= ZONA), 2.0, 1.0)


def peso_fn(cl, X, x, m):
    r = oof_rango(x, m).reindex(X.index)
    return np.where((cl.to_numpy() == 'BAJA+2') & (r.to_numpy() > LISTA), 2.0, 1.0)


# ---------------------------------------------------------------- H1: re-ordenador del borde
def post_borde(componentes_base, m, carpeta_base, carpeta_oof, carpeta_salida):
    """Segundo modelo en la zona 1-15.000. Train: filas de la ventana de m cuya predicción OOF las pone en la
    zona de su mes; objetivo BAJA+2; variables = las del vigente + percentil del puntaje OOF. Se aplica a la zona
    de m (según cada semilla del vigente) y el orden de la zona pasa a ser el promedio de rangos (vigente, chico)."""
    if (carpeta_salida / f'semillas_{m}.npy').exists():
        return
    t = time.perf_counter()
    oof = c.oof_ventana(componentes_base, m, carpeta_oof)
    train = c.ventana(m)
    X, y, w, nombres, X_m = c.leer([x for x in componentes_base if not getattr(x, 'peso', None)],
                                   train, [m], objetivo=m)
    ms = c.leer_meses(train, 3)
    ids = np.concatenate([c.mod.armar_variables(ms, x).index.to_numpy() for x in train])
    del ms
    cl = c.clases()
    filas, ys, score = [], [], []
    inicio = 0
    for x in train:
        n = int((oof.foto_mes == x).sum())
        o = oof[oof.foto_mes == x].set_index('numero_de_cliente')['prob']
        ids_x = ids[inicio:inicio + n]
        assert (o.index.to_numpy() == ids_x).all()
        pct = o.rank(pct=True).to_numpy()
        puesto = o.rank(ascending=False, method='first').to_numpy()
        sel = np.where(puesto <= ZONA)[0] + inicio
        k = cl[cl.foto_mes == x].set_index('numero_de_cliente')['clase_ternaria'].reindex(ids[sel])
        filas.append(sel)
        ys.append((k == 'BAJA+2').to_numpy().astype(int))
        score.append(pct[puesto <= ZONA])
        inicio += n
    sel = np.concatenate(filas)
    Xz = np.column_stack([X[sel], np.concatenate(score)]).astype(np.float32)
    yz = np.concatenate(ys)
    del X
    feats = nombres + ['score_pct']
    ids_m, Xp = X_m[m]
    Xp = Xp.to_numpy(np.float32)
    _, base = c.o4.leer_semillas(carpeta_base, m)
    params = {'objective': 'binary', 'verbosity': -1, 'num_leaves': 15, 'learning_rate': 0.05,
              'min_data_in_leaf': 100, 'feature_fraction': 0.5, 'bagging_fraction': 0.8, 'bagging_freq': 1,
              'deterministic': True, 'force_col_wise': True}
    salida = []
    for i, s in enumerate(c.SEMILLAS):
        b = pd.Series(base[i])
        pct_m = b.rank(pct=True).to_numpy()
        zona = (b.rank(ascending=False, method='first') <= ZONA).to_numpy()
        mo = lgb.train({**params, 'seed': s}, lgb.Dataset(Xz, yz, feature_name=feats), num_boost_round=300)
        pz = mo.predict(np.column_stack([Xp[zona], pct_m[zona]]).astype(np.float32))
        mezcla = 0.5 * pd.Series(pz).rank(pct=True).to_numpy() + 0.5 * pd.Series(base[i][zona]).rank(pct=True).to_numpy()
        f = base[i].copy()
        f[zona] = 1.0 + mezcla
        salida.append(f)
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    np.save(carpeta_salida / f'semillas_{m}.npy', np.array(salida))
    pd.Series(ids_m).to_csv(carpeta_salida / f'clientes_{m}.csv', index=False)
    print(f'  H1 borde {m}: {time.perf_counter() - t:.0f} s, zona de train {len(yz):,} filas '
          f'({yz.sum()} BAJA+2)', flush=True)


REGISTRO = {
    **v.COMPONENTES,
    'H1_borde': SimpleNamespace(nombre='H1_borde', post=post_borde),
    'H2_peso_fp': SimpleNamespace(nombre='H2_peso_fp', peso=peso_fp, usa_oof=True),
    'H3_peso_fn': SimpleNamespace(nombre='H3_peso_fn', peso=peso_fn, usa_oof=True),
}


def predecir(nombres, m, carpeta):
    """Predicciones de la variante (lista de componentes) para el mes m en `carpeta`."""
    cs = comps(nombres)
    entrenables = [x for x in cs if not getattr(x, 'post', None)]
    if any(getattr(x, 'usa_oof', False) for x in cs):
        sin = [x for x in entrenables if not getattr(x, 'peso', None)]
        clave = '+'.join(x.nombre for x in sin) or 'base'
        _OOF[m] = c.oof_ventana(sin, m, c.DATOS / f'oof_{clave}')
    posts = [x for x in cs if getattr(x, 'post', None)]
    if not posts:
        c.entrenar_mes(entrenables, m, carpeta, importancia=True)
        return
    assert len(posts) == 1
    crudo = carpeta / 'sin_post'
    if not entrenables and (c.DATOS / 'base' / f'semillas_{m}.npy').exists():
        crudo = c.DATOS / 'base'
    c.entrenar_mes(entrenables, m, crudo, importancia=True)
    clave = '+'.join(x.nombre for x in entrenables if not getattr(x, 'peso', None)) or 'base'
    posts[0].post(entrenables, m, crudo, c.DATOS / f'oof_{clave}', carpeta)


def main():
    c.utf8()
    h = sys.argv[1]
    assert h in REGISTRO, f'hipótesis desconocida: {h}'
    assert h in (c.AQUI / 'iteraciones.md').read_text(encoding='utf-8'), 'falta escribir la hipótesis antes'
    e = estado()
    n = e['iteracion'] + 1
    nombres = e['componentes'] + [h]
    carpeta = c.DATOS / f'it{n:02d}_{h}'
    inicio = datetime.now()
    t = time.perf_counter()
    for m in c.MESES_DECIDEN:
        predecir(nombres, m, carpeta)
    minutos = (time.perf_counter() - t) / 60
    fila = c.juzgar(f'it{n:02d} {h} (sobre {e["vigente"]})', carpeta, c.Path(e['carpeta']))
    fila.update({'iteracion': n, 'hipotesis': h, 'vigente_antes': e['vigente'], 'componentes': nombres,
                 'minutos_2_meses': round(minutos, 1), 'inicio': inicio.strftime('%Y-%m-%d %H:%M'),
                 'fin': datetime.now().strftime('%Y-%m-%d %H:%M')})
    print(c.linea(fila), flush=True)
    todos = json.loads(RES_JSON.read_text(encoding='utf-8')) if RES_JSON.exists() else []
    todos.append(fila)
    RES_JSON.write_text(json.dumps(todos, indent=1, ensure_ascii=False, default=float), encoding='utf-8')
    tsv = {k: fila[k] for k in ('iteracion', 'inicio', 'fin', 'hipotesis', 'vigente_antes', 'resultado')}
    tsv.update({f'delta_{m}_M': round(fila[f'delta_{m}'] / 1e6, 2) for m in c.MESES_DECIDEN})
    tsv.update({'delta_media_M': round(fila['delta_media'] / 1e6, 2),
                'delta_3900_media_M': round(fila['delta_3900_media'] / 1e6, 2),
                'delta_auc_media': fila['delta_auc_media'], 'minutos_2_meses': fila['minutos_2_meses']})
    pd.DataFrame([tsv]).to_csv(RES_TSV, sep='\t', index=False, mode='a', header=not RES_TSV.exists())
    e['iteracion'] = n
    if fila['resultado'] == 'mantenido':
        e.update({'vigente': f'it{n:02d}', 'componentes': nombres, 'carpeta': str(carpeta)})
        print(f'NUEVO VIGENTE: it{n:02d} = {nombres}', flush=True)
    ESTADO.write_text(json.dumps(e, indent=1, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
