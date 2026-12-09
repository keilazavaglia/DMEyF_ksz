#!/bin/bash
# Corre las iteraciones en orden, una por vez, después de que termine la fase 0.
cd "$(dirname "$0")"
until grep -q "FASE 0 COMPLETA\|Traceback" log_fase0.txt; do sleep 30; done
grep -q Traceback log_fase0.txt && { echo "FASE 0 FALLÓ"; exit 1; }
for h in H1_borde H3_peso_fn H2_peso_fp H4_productos H5_cronico; do
  ../../.venv/Scripts/python.exe -u probar.py $h >> log_iteraciones.txt 2>&1 || { echo "FALLÓ $h"; exit 1; }
done
echo "COLA TERMINADA"
