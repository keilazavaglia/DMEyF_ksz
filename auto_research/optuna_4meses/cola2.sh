#!/usr/bin/env bash
# Segunda parte de la cola nocturna (05/12), en serie, después de cola.sh:
#   re-chequeos con el modelo 4m (se retoman: peso1 ya está) -> tarea 6 (solo si gana una ventana larga)
#   -> control del pipeline con el modelo 4m como principal (202004, tiempo del mes completo).
# Uso (desde py):  bash auto_research/optuna_4meses/cola2.sh
cd "$(dirname "$0")/../.."
PY=.venv/Scripts/python.exe
LOG=auto_research/optuna_4meses/cola_log.txt

until grep -q "cola terminada" $LOG 2>/dev/null; do sleep 30; done

echo "$(date '+%F %T') arranca tarea 5 (retoma)" >> $LOG
$PY -u auto_research/rechequeo_4m/correr.py > auto_research/rechequeo_4m/log.txt 2>&1
echo "$(date '+%F %T') tarea 5 terminó con código $?" >> $LOG

# Condición de la tarea 6: ventana6 mantenido (2019) o 3b gana con la regla del 2 x 2 (2020).
V6=$($PY -c "import json;r=json.load(open('auto_research/rechequeo_4m/resultado.json',encoding='utf-8'));print(r.get('ventana6',{}).get('resultado',''))" 2>/dev/null)
B3=$(grep -c "jaqui_hp_v10: .*-> GANA" exploratorio_2020/comparacion_jaqui/log_2x2.txt 2>/dev/null)
echo "$(date '+%F %T') condición tarea 6: ventana6='$V6', 3b gana=$B3" >> $LOG
if [ "$V6" = "mantenido" ] || [ "$B3" != "0" ]; then
  $PY -u auto_research/optuna_largo/correr.py > auto_research/optuna_largo/log.txt 2>&1
  echo "$(date '+%F %T') tarea 6 terminó con código $?" >> $LOG
else
  echo "$(date '+%F %T') tarea 6 NO corre: ninguna ventana larga ganó" >> $LOG
fi

$PY -u auto_research/optuna_4meses/control_pipeline.py > auto_research/optuna_4meses/log_control_pipeline.txt 2>&1
echo "$(date '+%F %T') control del pipeline terminó con código $?" >> $LOG
echo "$(date '+%F %T') cola2 terminada" >> $LOG
