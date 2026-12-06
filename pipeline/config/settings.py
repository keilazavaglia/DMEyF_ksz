"""Configuración única del pipeline.

Todo lo que puede cambiar entre máquinas o entre corridas vive acá: carpetas, hilos, memoria,
límite de tiempo, estrategias activas y elegida, corte. Las rutas relativas se resuelven contra la
carpeta del pipeline, así el código corre igual desde cualquier directorio y en cualquier máquina
(la PC con Windows o una VM con Linux).

Se puede pisar cualquier campo con un archivo JSON (`--config archivo.json`) o con variables de
entorno PIPELINE_<CAMPO> (por ejemplo PIPELINE_THREADS=4), útil en una VM sin tocar el código.

Adaptado del pipeline de Jaqui (pipeline_c2). Cambios nuestros (06/12/2026):
  - estrategias S1 principal / S2 congelada / S3 sombra (ver DISENO_PIPELINE.md, sección 5);
  - corte = N fijo de envíos (n_send = 4.100) en vez de un porcentaje;
  - semillas fijas 100..109 (las del auto-research) en vez de derivarlas de un número maestro;
  - columnas, tipos y lista de montos del esquema congelado de 2019 (config/esquema_2019.json).
"""
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    # Carpetas (relativas a la carpeta del pipeline)
    input_dir: str = 'input'
    output_dir: str = 'output'
    store_dir: str = 'store'

    # Esquema congelado de 2019 (columnas, tipos y lista fija de montos), versionado en git.
    # Lo arma una sola vez tools/esquema_2019.py a partir del archivo crudo.
    schema_file: str = 'config/esquema_2019.json'

    # Archivo crudo de la competencia del que `setup` carga la historia (se pisa con --historia o en pc_ksz.json).
    history_file: str = 'data/competencia_02_crudo.csv.gz'
    # Historia permitida para definir estrategias (consigna): 201901–201912. 201912 no tiene clase.
    history_first_month: int = 201901
    history_last_month: int = 201912
    # Meses de referencia para el PSI: los meses 2019 con clase completa con los que se definieron las estrategias.
    reference_last_month: int = 201910
    # Primer mes que entra por input/ y se predice.
    first_production_month: int = 202001

    # Ganancia de la campaña
    profit_hit: float = 1_072_500      # cada BAJA+2 contactado
    profit_cost: float = 27_500        # cada contacto que no es BAJA+2

    # Corte: cantidad fija de clientes con enviar = 1 (decisión de KSZ, 06/12/2026). Igual para las tres
    # estrategias, así se comparan en igualdad de condiciones.
    n_send: int = 4100

    # Producción
    time_limit_minutes: float = 15
    strategies: list = field(default_factory=lambda: ['s1_principal', 's2_congelada', 's3_sombra'])
    # La elegida: escribe la salida y corre primero, contra el reloj. S2 es el respaldo si la elegida falla.
    champion: str = 's1_principal'
    # Margen de seguridad: una semilla no empieza si al terminar quedarían menos de estos segundos.
    time_reserve_seconds: float = 120

    # Semillas: 100, 101, ..., 100 + n_seeds - 1 (las mismas del auto-research, para poder comparar).
    seed_base: int = 100
    n_seeds: int = 10

    # Máquina: 0 = todos los núcleos. La memoria de DuckDB se limita para que entre en 16 GB.
    threads: int = 0
    duckdb_memory_limit: str = '6GB'

    # Dashboard
    dashboard_port: int = 8501

    # Prueba rápida del circuito completo (2 semillas, 20 árboles). Los resultados no sirven para decidir.
    quick_test: bool = False

    # ---- valores derivados ----
    def path(self, value) -> Path:
        p = Path(value)
        return p if p.is_absolute() else ROOT / p

    @property
    def input_path(self) -> Path:
        return self.path(self.input_dir)

    @property
    def output_path(self) -> Path:
        return self.path(self.output_dir)

    @property
    def store_path(self) -> Path:
        return self.path(self.store_dir)

    @property
    def n_threads(self) -> int:
        return self.threads if self.threads > 0 else (os.cpu_count() or 1)

    @property
    def seeds(self) -> list[int]:
        n = 2 if self.quick_test else self.n_seeds
        return [self.seed_base + i for i in range(n)]

    def to_dict(self):
        return asdict(self)


def load_settings(config_file: str | None = None) -> Settings:
    """Valores por defecto < archivo JSON < variables de entorno PIPELINE_<CAMPO>."""
    s = Settings()
    if config_file:
        for key, value in json.loads(Path(config_file).read_text(encoding='utf-8')).items():
            if not hasattr(s, key):
                raise ValueError(f"Campo desconocido en {config_file}: '{key}'")
            setattr(s, key, value)
    for f in fields(s):
        env = os.environ.get(f'PIPELINE_{f.name.upper()}')
        if env is None:
            continue
        current = getattr(s, f.name)
        if isinstance(current, bool):
            setattr(s, f.name, env.strip().lower() in ('1', 'true', 'si', 'sí', 'yes'))
        elif isinstance(current, (list, dict)):
            setattr(s, f.name, json.loads(env))
        else:
            setattr(s, f.name, type(current)(env))
    return s
