"""Modelado: LightGBM (undersampling por árbol, semillas, caché) y carga de meses.
Sin Optuna: los hiperparámetros ya se eligieron con 2019 en el auto-research y están fijos en cada estrategia."""
from . import lgbm
from .data import MonthsData, feature_names, load_months
