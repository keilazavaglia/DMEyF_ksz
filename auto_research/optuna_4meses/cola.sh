#!/usr/bin/env bash
# Cola nocturna (pedido de KSZ, 04/12: "corre todo"), todo en serie, nada en paralelo:
#   espera a que termine correr_r1.py (tareas 1 y 2) -> tarea 4 (Optuna 4 meses + juez)
#   -> tarea 5 (re-chequeos, si el modelo 4m no salió descartado) -> 3a -> 3b.
# Si una tarea falla, se anota y se sigue con la siguiente independiente.
# Uso (desde py):  bash auto_research/optuna_4meses/cola.sh
cd "$(dirname "$0")/../.."
PY=.venv/Scripts/python.exe
LOG=auto_research/optuna_4meses/cola_log.txt

corriendo() {
  powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { \$_.CommandLine -like '*$1*' }).Count" | tr -d '\r'
}

while [ "$(corriendo correr_r1.py)" != "0" ] && [ -n "$(corriendo correr_r1.py)" ]; do sleep 30; done
echo "$(date '+%F %T') arranca tarea 4" >> $LOG

$PY -u auto_research/optuna_4meses/correr.py > auto_research/optuna_4meses/log.txt 2>&1
echo "$(date '+%F %T') tarea 4 terminó con código $?" >> $LOG

if grep -q '"resultado": "descartado' auto_research/optuna_4meses/resultado.json 2>/dev/null; then
  echo "$(date '+%F %T') modelo 4m descartado: se saltea la tarea 5" >> $LOG
elif [ -f auto_research/optuna_4meses/resultado.json ] && [ -f auto_research/rechequeo_4m/correr.py ]; then
  $PY -u auto_research/rechequeo_4m/correr.py > auto_research/rechequeo_4m/log.txt 2>&1
  echo "$(date '+%F %T') tarea 5 terminó con código $?" >> $LOG
else
  echo "$(date '+%F %T') tarea 5 no corrió (sin resultado de la 4 o sin script)" >> $LOG
fi

S=exploratorio_2020/comparacion_jaqui/correr_r1.py
$PY -u $S grandes 4 > exploratorio_2020/comparacion_jaqui/log_3a.txt 2>&1
echo "$(date '+%F %T') 3a terminó con código $?" >> $LOG
$PY -u $S grandes 10 > exploratorio_2020/comparacion_jaqui/log_3b.txt 2>&1
echo "$(date '+%F %T') 3b terminó con código $?" >> $LOG
$PY -u $S evaluar_2x2 > exploratorio_2020/comparacion_jaqui/log_2x2.txt 2>&1
echo "$(date '+%F %T') cola terminada" >> $LOG
