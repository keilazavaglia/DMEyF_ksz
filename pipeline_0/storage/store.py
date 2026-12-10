"""Dónde vive cada cosa calculada. Nada se calcula dos veces: si está acá, se lee.

    store/
      historia/
        crudo/<yyyymm>.parquet     cada mes tal como llegó (con los tipos del esquema 2019)
        esquema.json               columnas, tipos y montos de referencia (copia de config/esquema_2019.json)
        clases.parquet             clase_ternaria de cada cliente y mes (se recalcula al llegar un mes; es barato)
      features/
        reparado/<yyyymm>.parquet  el mes con las variables rotas reparadas (R1); lo comparten todas las recetas
        <receta>/<yyyymm>.parquet  variables finales de cada receta (lo que lee LightGBM)
      scores/<estrategia>/<yyyymm>.parquet
      modelos/<familia>/<meses>_<hash>/semilla_<s>.txt
      pipeline.sqlite              corridas, pasos, alertas, archivos procesados, perfil, métricas
      logs/pipeline.log

Toda escritura es atómica: se escribe un archivo temporal y recién al final se renombra. Si la corrida
se corta a la mitad no queda un archivo a medio escribir que parezca bueno.
"""
import json
import os
from pathlib import Path


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.history_dir = self.root / 'historia'
        self.raw_dir = self.history_dir / 'crudo'
        self.schema_path = self.history_dir / 'esquema.json'
        self.labels_path = self.history_dir / 'clases.parquet'
        self.db_path = self.root / 'pipeline.sqlite'
        self.log_dir = self.root / 'logs'
        for d in (self.raw_dir, self.log_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ---- historia cruda ----
    def raw_path(self, month: int) -> Path:
        return self.raw_dir / f'{month}.parquet'

    def has_month(self, month: int) -> bool:
        return self.raw_path(month).exists()

    def months(self) -> list[int]:
        return sorted(int(p.stem) for p in self.raw_dir.glob('*.parquet') if p.stem.isdigit())

    def raw_glob(self) -> str:
        return (self.raw_dir / '*.parquet').as_posix()

    # ---- esquema de referencia ----
    def read_schema(self) -> dict | None:
        return json.loads(self.schema_path.read_text(encoding='utf-8')) if self.schema_path.exists() else None

    def write_schema(self, schema: dict):
        write_text_atomic(self.schema_path, json.dumps(schema, indent=2, ensure_ascii=False))

    # ---- variables, scores y modelos ----
    def repaired_path(self, month: int) -> Path:
        return self.root / 'features' / 'reparado' / f'{month}.parquet'

    def features_path(self, recipe: str, month: int) -> Path:
        return self.root / 'features' / recipe / f'{month}.parquet'

    def scores_path(self, strategy: str, month: int) -> Path:
        return self.root / 'scores' / strategy / f'{month}.parquet'

    def models_dir(self, family: str) -> Path:
        return self.root / 'modelos' / family


def tmp_path(path: Path) -> Path:
    """Archivo temporal al lado del definitivo (mismo disco, así el renombre es atómico)."""
    return path.with_name(f'.{path.name}.tmp')


def commit(tmp: Path, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    os.replace(tmp, path)


def write_text_atomic(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tmp_path(path)
    tmp.write_text(text, encoding='utf-8')
    commit(tmp, path)
