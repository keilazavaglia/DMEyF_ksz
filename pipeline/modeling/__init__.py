"""Modelado: LightGBM (undersampling por árbol, semillas, caché), carga de meses. (Sin Optuna: los hiperparámetros vienen fijos en params.json.)"""
from . import lgbm
from .data import MonthsData, feature_names, load_months
