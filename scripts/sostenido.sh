#!/usr/bin/env bash
# sostenido.sh - Ejecuta dgemm en bucle durante DURACION segundos mientras se monitoriza.
# Uso:  sudo -E scripts/sostenido.sh <n> [duracion_s]      Ej.: sudo -E scripts/sostenido.sh 1536 900
# Resultado: resultados/$MAQ/p3_sostenido.csv  +  logs/$MAQ/p3_sostenido_monitor.csv
set -u
N=$1; DURACION=${2:-900}
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
mkdir -p "resultados/$MAQ" "logs/$MAQ"
CSV="resultados/$MAQ/p3_sostenido.csv"

echo "Dejando la CPU en reposo 60 s para empezar en frio..."; sleep 60
scripts/monitor.sh p3_sostenido & MON=$!
echo "maquina,iteracion,segundos,tiempo_s,gflops,estado" > "$CSV"
T0=$(date +%s); i=0
while [ $(( $(date +%s) - T0 )) -lt "$DURACION" ]; do
    i=$((i+1))
    L=$(bin/bench dgemm "$N")
    S=$(( $(date +%s) - T0 ))
    echo "$L" | awk -F, -v OFS=, -v m="$MAQ" -v i="$i" -v s="$S" '{print m,i,s,$3,$4,$6}' >> "$CSV"
    echo "t=${S}s  iteracion $i: $L"
done
kill $MON; wait $MON 2>/dev/null
echo "Hecho. Resultados en $CSV y logs/$MAQ/p3_sostenido_monitor.csv"
