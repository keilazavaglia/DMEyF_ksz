"""Configuración única del pipeline.

Todo lo que puede cambiar entre máquinas o entre corridas vive acá: carpetas, hilos, memoria,
límite de tiempo, estrategias activas y elegida. Las rutas relativas se resuelven contra la
carpeta del pipeline, así el código corre igual desde cualquier directorio y en cualquier máquina.

Se puede pisar cualquier campo con un archivo JSON (`--config archivo.json`) o con variables de
entorno PIPELINE_<CAMPO> (por ejemplo PIPELINE_THREADS=4), útil en una VM sin tocar el código.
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

    # Archivo crudo de la competencia (dentro del repositorio, para poder correr todo desde cero en otra máquina).
    history_file: str = 'data/competencia_02_crudo.csv.gz'

    # Historia inicial: los meses que se cargan con `main.py setup` (los únicos que pueden usarse
    # para definir estrategias, según la consigna).
    history_first_month: int = 201901
    history_last_month: int = 201912
    # Meses de referencia para el PSI y la "historia normal" de cada variable: los meses 2019 con clase completa,
    # con los que se definen las estrategias.
    reference_last_month: int = 201910

    # Ganancia de la campaña
    profit_hit: float = 1_072_500      # cada BAJA+2 contactado
    profit_cost: float = 27_500        # cada contacto que no es BAJA+2

    # Producción
    time_limit_minutes: float = 15
    # Corren tres (decisión de KSZ, 10/12/2026): S1 principal (4m), S2 congelada (respaldo) y S3 sombra (retadora).
    strategies: list = field(default_factory=lambda: ['s1_principal', 's2_congelada', 's3_sombra'])
    # La principal del mes: entrena contra el reloj y genera la salida. Por defecto, la S1; pasa a ser la retadora
    # (S3) si en los últimos `switch_months` meses medidos le ganó por más de `switch_margin_per_month` por mes en
    # promedio (strategies/selection.py, regla de Jaqui). Para apagar la regla: challenger = '' (la S1 manda siempre).
    champion: str = 's1_principal'
    challenger: str = 's3_sombra'
    switch_months: int = 3
    switch_margin_per_month: float = 5_000_000
    # Respaldo: no entrena en producción (predice en segundos); genera la salida si la principal falla.
    backup: str = 's2_congelada'
    # Corte (cambio nuestro): porcentaje de clientes con enviar = 1, el mismo para las tres. 3,1 %: máximo de la suma
    # de las curvas de ganancia 2019 (jul–sep) del 4m en 3,12 %, plano (< 1 M) entre 2,98 % y 3,31 %
    # (auto_research/n_fijo_4m/curvas_2019.csv). En 2020 ene–jul empata con N fijo 4.100.
    share: float = 0.031
    # Margen de seguridad: una semilla no empieza si al terminar quedarían menos de estos segundos.
    time_reserve_seconds: float = 120
    # Reloj de las que corren después de la salida (cambio nuestro): la S3 no empieza una semilla que termine
    # después de estos minutos desde que entró el archivo; predice con las que tenga y avisa.
    others_limit_minutes: float = 14.5

    # Semillas fijas (cambio nuestro): seed_base, seed_base + 1, ... (100–109, las del auto-research).
    seed_base: int = 100
    # Número maestro de Jaqui: ya no lo usa ninguna estrategia registrada (queda por compatibilidad).
    master_seed: int = 6389

    # Máquina: 0 = todos los núcleos. La memoria de DuckDB se limita para que entre en 16 GB.
    threads: int = 0
    duckdb_memory_limit: str = '6GB'

    # Dashboard
    dashboard_port: int = 8501

    # Prueba rápida del circuito completo (pocos intentos, pocas semillas, pocos árboles). Los resultados no
    # sirven para decidir nada; los catálogos van a store/ en vez de strategies/.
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

    def to_dict(self):
        return asdict(self)


def load_settings(config_file: str | None = None) -> Settings:
    """Valores por defecto < archivo JSON < variables de entorno PIPELINE_<CAMPO>."""
    s = Settings()
    if config_file:
        for key, value in json.loads(Path(config_file).read_text()).items():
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
