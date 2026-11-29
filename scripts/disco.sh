#!/usr/bin/env bash
# disco.sh - Ejecuta cdm.fio N veces y guarda MB/s secuencial, IOPS 4K y latencia p99.
# Uso:  sudo -E scripts/disco.sh [repeticiones]        (por defecto 10, ~80 s cada una)
set -u
N=${1:-10}
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
mkdir -p "resultados/$MAQ" "logs/$MAQ/fio"
CSV="resultados/$MAQ/p4_disco.csv"
echo "maquina,ejecucion,seq_lectura_MBs,iops_4k_q32,lat_p99_4k_q1_us,estado" > "$CSV"
for i in $(seq 1 "$N"); do
    sync; echo 3 > /proc/sys/vm/drop_caches          # vacia la cache de disco de Linux
    J="logs/$MAQ/fio/run_$i.json"
    fio scripts/cdm.fio --output-format=json --output="$J"
    echo "$MAQ,$i,$(python3 scripts/parsea.py fio "$J")" >> "$CSV"
    echo "[disco] ejecucion $i/$N: $(tail -n 1 "$CSV")"
    sleep 10                                          # deja enfriar el SSD
done
echo "Hecho. Resultados en $CSV"
