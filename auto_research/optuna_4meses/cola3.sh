#!/usr/bin/env bash
# Tercera parte (05/12): 3b había fallado (faltaba 201812 para los lags de la ventana de 10 meses en 202001;
# arreglado en correr_r1.predecir). Se corre 3b, la tabla 2 x 2 y se vuelve a evaluar la condición de la
# tarea 6 (ahora con 3b de verdad). Lanzada como proceso independiente de la sesión de Claude.
# Uso (desde py):  bash auto_research/optuna_4meses/cola3.sh
cd "$(dirname "$0")/../.."
export PYTHONIOENCODING=utf-8
PY=.venv/Scripts/python.exe
LOG=auto_research/optuna_4meses/cola_log.txt
S=exploratorio_2020/comparacion_jaqui/correr_r1.py

echo "$(date '+%F %T') arranca cola3: 3b (reintento)" >> $LOG
$PY -u $S grandes 10 > exploratorio_2020/comparacion_jaqui/log_3b.txt 2>&1
echo "$(date '+%F %T') 3b terminó con código $?" >> $LOG
$PY -u $S evaluar_2x2 > exploratorio_2020/comparacion_jaqui/log_2x2.txt 2>&1
echo "$(date '+%F %T') 2x2 terminó con código $?" >> $LOG

V6=$($PY -c "import json;r=json.load(open('auto_research/rechequeo_4m/resultado.json',encoding='utf-8'));print(r.get('ventana6',{}).get('resultado',''))" 2>/dev/null)
B3=$(grep -c "jaqui_hp_v10: .*-> GANA" exploratorio_2020/comparacion_jaqui/log_2x2.txt 2>/dev/null)
echo "$(date '+%F %T') condición tarea 6 (con 3b real): ventana6='$V6', 3b gana=$B3" >> $LOG
if [ "$V6" = "mantenido" ] || [ "$B3" != "0" ]; then
  $PY -u auto_research/optuna_largo/correr.py > auto_research/optuna_largo/log.txt 2>&1
  echo "$(date '+%F %T') tarea 6 terminó con código $?" >> $LOG
else
  echo "$(date '+%F %T') tarea 6 NO corre: ninguna ventana larga ganó" >> $LOG
fi
echo "$(date '+%F %T') cola3 terminada" >> $LOG
