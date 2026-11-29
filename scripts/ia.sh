#!/usr/bin/env bash
# ia.sh - Inferencia de un LLM local con llama-bench: tokens/s y energia.
# Uso:  sudo -E scripts/ia.sh <modelo.gguf> [repeticiones]     (por defecto 30)
set -u
MODELO=$1; N=${2:-30}
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
LB=${LB:-$HOME/llama.cpp/build/bin/llama-bench}
RAPL=/sys/class/powercap/intel-rapl:0/energy_uj
mkdir -p "resultados/$MAQ" "logs/$MAQ/ia"
CSV="resultados/$MAQ/p5_ia.csv"
echo "maquina,ejecucion,prompt_tok_s,gen_tok_s,energia_J,estado" > "$CSV"
"$LB" -m "$MODELO" -p 512 -n 128 -r 1 > /dev/null 2>&1      # calentamiento
for i in $(seq 1 "$N"); do
    J="logs/$MAQ/ia/run_$i.json"
    E0=$(cat "$RAPL" 2>/dev/null)
    "$LB" -m "$MODELO" -p 512 -n 128 -r 1 -o json > "$J" 2>/dev/null
    E1=$(cat "$RAPL" 2>/dev/null)
    EN=""; [ -n "$E0" ] && [ -n "$E1" ] && [ "$E1" -ge "$E0" ] && EN=$(echo "scale=2; ($E1-$E0)/1000000" | bc)
    R=$(python3 scripts/parsea.py llama "$J")
    echo "$MAQ,$i,$(echo "$R" | cut -d, -f1-2),$EN,$(echo "$R" | cut -d, -f3)" >> "$CSV"
    echo "[ia] ejecucion $i/$N: $(tail -n 1 "$CSV")"
    sleep 2
done
echo "Hecho. Resultados en $CSV"
