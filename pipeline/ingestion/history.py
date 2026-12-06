"""Paso 'preparar_almacen' (flujo setup): deja el almacén listo para recibir meses.

Cambio nuestro respecto del pipeline de Jaqui: ella cargaba 201901–201912 de una vez desde el archivo crudo.
Acá la historia 2019 entra DE A UN MES por input/, por el mismo camino que un mes de 2020 (pedido de KSZ,
06/12/2026): así se prueba el pipeline de a poco y la historia se arma igual que en producción.

Lo único que hace falta antes del primer mes es el esquema de referencia: las columnas, sus tipos y la lista
fija de montos. Está congelado en config/esquema_2019.json (versionado en git; lo arma tools/esquema_2019.py)
y se copia al almacén. Los chequeos de cada mes comparan contra él.
"""
import json

from config import Outcome, StopRun


def ensure_schema(ctx) -> bool:
    """Copia el esquema congelado al almacén si todavía no está. Devuelve True si lo copió."""
    store, s = ctx.store, ctx.settings
    if store.read_schema() is not None:
        return False
    src = s.path(s.schema_file)
    if not src.exists():
        raise StopRun(f'Falta el esquema congelado {src}: correr tools/esquema_2019.py (ver README).')
    schema = json.loads(src.read_text(encoding='utf-8'))
    for key in ('columns', 'money'):
        if key not in schema:
            raise StopRun(f'El esquema {src} no tiene "{key}"')
    store.write_schema(schema)
    return True


def prepare_store(ctx) -> Outcome:
    copied = ensure_schema(ctx)
    schema = ctx.store.read_schema()
    n = len(schema['columns'])
    if not copied:
        return Outcome(f'El almacén ya tenía el esquema ({n} columnas, {len(schema["money"])} montos).', reused=True)
    return Outcome(f'Esquema copiado al almacén: {n} columnas, {len(schema["money"])} montos (lista fija). '
                   f'Ahora se cargan los meses de a uno: copiar 201901.csv a input/ y correr `main.py run`.')
