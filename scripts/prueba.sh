#!/usr/bin/env bash
# prueba.sh - Ejecuta una prueba del benchmark propio N veces y guarda un CSV.
# Uso:  sudo -E scripts/prueba.sh <nombre> <repeticiones> <comando...>
# Ej.:  sudo -E scripts/prueba.sh p1_cpu 30 bin/bench dgemm 1536
# Resultado: resultados/$MAQ/<nombre>.csv (una fila por ejecucion)
set -u
NOMBRE=$1; N=$2; shift 2
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
CALENTAMIENTO=${CALENTAMIENTO:-3}   # ejecuciones descartadas al principio
PAUSA=${PAUSA:-2}                   # segundos de reposo entre ejecuciones
LIMITE=${LIMITE:-600}               # segundos maximos por ejecucion (timeout)

mkdir -p "resultados/$MAQ" "logs/$MAQ"
CSV="resultados/$MAQ/$NOMBRE.csv"
TMP=$(mktemp -d)
RAPL=/sys/class/powercap/intel-rapl:0/energy_uj
perf stat -e cycles,instructions -o /dev/null true >/dev/null 2>&1 && PERF=1 || PERF=0
[ $PERF -eq 0 ] && echo "AVISO: perf no funciona; ciclos, instrucciones e IPC quedaran vacios."
[ -r "$RAPL" ] || echo "AVISO: no se puede leer RAPL ($RAPL); la energia quedara vacia. Usa sudo -E."

leer_energia() { [ -r "$RAPL" ] && cat "$RAPL" || echo ""; }
energia_julios() {   # (inicio, fin) en microjulios -> julios, corrigiendo el desbordamiento
    local e0=$1 e1=$2 max
    [ -z "$e0" ] || [ -z "$e1" ] && { echo ""; return; }
    max=$(cat /sys/class/powercap/intel-rapl:0/max_energy_range_uj)
    [ "$e1" -lt "$e0" ] && e1=$((e1 + max))
    echo "scale=3; ($e1 - $e0)/1000000" | bc
}

ejecutar() {   # ejecuta una vez y deja la salida en $TMP
    if [ $PERF -eq 1 ]; then
        timeout "$LIMITE" perf stat -x, -e cycles,instructions -o "$TMP/perf.txt" -- "$@" > "$TMP/out.txt"
    else
        timeout "$LIMITE" "$@" > "$TMP/out.txt"
    fi
}

echo "Calentamiento: $CALENTAMIENTO ejecuciones (no se guardan)..."
for i in $(seq 1 "$CALENTAMIENTO"); do ejecutar "$@"; sleep "$PAUSA"; done

[ -f "$CSV" ] || echo "maquina,prueba,ejecucion,parametro,tiempo_s,valor,unidad,estado,energia_J,ciclos,instrucciones,ipc,hora" > "$CSV"
for i in $(seq 1 "$N"); do
    rm -f "$TMP/perf.txt"
    E0=$(leer_energia)
    ejecutar "$@"; RC=$?
    E1=$(leer_energia)
    HORA=$(date +%H:%M:%S)
    if [ $RC -eq 124 ] || [ ! -s "$TMP/out.txt" ]; then          # timeout o caida
        LINEA="$NOMBRE,,,,,NO_RESULT"
    else
        LINEA=$(tail -n 1 "$TMP/out.txt")
    fi
    ENERGIA=$(energia_julios "$E0" "$E1")
    CICLOS=""; INSTR=""; IPC=""
    if [ -s "$TMP/perf.txt" ]; then    # suma nucleos P y E en CPU hibridas
        CICLOS=$(awk -F, '$3 ~ /cycles/ && $1 ~ /^[0-9]+$/ {s+=$1} END {if (s) print s}' "$TMP/perf.txt")
        INSTR=$(awk -F, '$3 ~ /instructions/ && $1 ~ /^[0-9]+$/ {s+=$1} END {if (s) print s}' "$TMP/perf.txt")
        [ -n "$CICLOS" ] && [ -n "$INSTR" ] && IPC=$(echo "scale=3; $INSTR/$CICLOS" | bc)
    fi
    echo "$MAQ,$LINEA,$ENERGIA,$CICLOS,$INSTR,$IPC,$HORA" | awk -F, -v OFS=, -v i="$i" '{ $2=$2; print $1,$2,i,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12 }' >> "$CSV"
    echo "[$NOMBRE] ejecucion $i/$N: $(tail -n 1 "$CSV")"
    sleep "$PAUSA"
done
rm -rf "$TMP"
echo "Hecho. Resultados en $CSV"
