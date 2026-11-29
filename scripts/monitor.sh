#!/usr/bin/env bash
# monitor.sh - Registra cada segundo frecuencia, temperatura y potencia de la CPU.
# Uso:  sudo -E scripts/monitor.sh <nombre>  &     (se para con: kill %1  o  Ctrl+C)
# Resultado: logs/$MAQ/<nombre>_monitor.csv  y  logs/$MAQ/<nombre>.sar (sar del Tema 4)
set -u
NOMBRE=$1
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
mkdir -p "logs/$MAQ"
OUT="logs/$MAQ/${NOMBRE}_monitor.csv"
RAPL=/sys/class/powercap/intel-rapl:0/energy_uj

# sar (paquete sysstat): CPU, memoria, disco y red cada segundo, en binario
command -v sar >/dev/null && { sar -o "logs/$MAQ/$NOMBRE.sar" 1 >/dev/null 2>&1 & SARPID=$!; }
trap '[ -n "${SARPID:-}" ] && kill $SARPID 2>/dev/null; exit 0' INT TERM

echo "segundos,hora,mhz_media,temp_max_C,potencia_W" > "$OUT"
T0=$(date +%s.%N); E_ANT=$( [ -r "$RAPL" ] && cat "$RAPL" ); T_ANT=$T0
while true; do
    sleep 1
    AHORA=$(date +%s.%N)
    # Frecuencia media de todos los nucleos (MHz)
    MHZ=$(awk '{s+=$1; n++} END {if (n) printf "%.0f", s/n/1000}' /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq 2>/dev/null)
    # Temperatura maxima de todos los sensores (grados C)
    TEMP=$(cat /sys/class/hwmon/hwmon*/temp*_input 2>/dev/null | sort -n | tail -n 1 | awk '{printf "%.1f", $1/1000}')
    # Potencia del paquete de la CPU a partir del contador RAPL (W = J/s)
    POT=""
    if [ -r "$RAPL" ]; then
        E=$(cat "$RAPL")
        [ "$E" -ge "$E_ANT" ] && POT=$(echo "scale=2; ($E - $E_ANT)/1000000/($AHORA - $T_ANT)" | bc)
        E_ANT=$E
    fi
    T_ANT=$AHORA
    echo "$(echo "$AHORA - $T0" | bc | awk '{printf "%.0f", $1}'),$(date +%H:%M:%S),$MHZ,$TEMP,$POT" >> "$OUT"
done
