#!/usr/bin/env bash
# red.sh - Mide la red contra un servidor iperf3 (otro PC con: iperf3 -s).
# Uso:  scripts/red.sh <IP_servidor> [repeticiones]      (por defecto 30)
set -u
SERV=$1; N=${2:-30}
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
mkdir -p "resultados/$MAQ" "logs/$MAQ/red"
CSV="resultados/$MAQ/p5_red.csv"
echo "maquina,ejecucion,tcp_Mbits,ping_ms,jitter_udp_ms,perdida_udp_pct,estado" > "$CSV"
for i in $(seq 1 "$N"); do
    T="logs/$MAQ/red/tcp_$i.json"; U="logs/$MAQ/red/udp_$i.json"
    iperf3 -c "$SERV" -t 10 -O 2 -J > "$T"                 # TCP 10 s (descarta los 2 primeros)
    iperf3 -c "$SERV" -u -b 500M -t 5 -J > "$U"            # UDP a 500 Mbit/s: jitter y perdida
    PING=$(ping -c 20 -i 0.2 "$SERV" | awk -F/ '/^rtt|^round-trip/ {print $5}')   # media en ms
    R=$(python3 scripts/parsea.py iperf "$T" "$U")
    echo "$MAQ,$i,$(echo "$R" | cut -d, -f1),$PING,$(echo "$R" | cut -d, -f2-)" >> "$CSV"
    echo "[red] ejecucion $i/$N: $(tail -n 1 "$CSV")"
    sleep 2
done
echo "Hecho. Resultados en $CSV"
