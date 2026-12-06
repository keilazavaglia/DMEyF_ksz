"""Ingesta: preparar el almacén, lectura y chequeos del archivo mensual, alta del mes en la historia, clases."""
from .history import ensure_schema, load_history, prepare_store
from .labels import update_labels
from .monthly import append_month, month_from_name, new_files, read_file, sha256
