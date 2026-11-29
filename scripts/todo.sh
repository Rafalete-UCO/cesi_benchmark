#!/usr/bin/env bash
# todo.sh - Lanza seguidas las pruebas obligatorias P1, P2 y P3 (unos 30 min por maquina).
# Uso:  cd ~/cesi && export MAQ=portatil && sudo -E scripts/todo.sh
set -u
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
N=${N:-30}
scripts/registra_hw.sh
echo "== P1 CPU: dgemm 2048, $N ejecuciones";            scripts/prueba.sh p1_cpu "$N" bin/bench dgemm 2048
echo "== P1b cargas para el test pareado del Tema 5"
for n in 512 768 1024 1536 2048; do CALENTAMIENTO=1 scripts/prueba.sh p1b_cargas 10 bin/bench dgemm "$n"; done
echo "== P2 ancho de banda: triada 512 MB por array";     scripts/prueba.sh p2_triad "$N" bin/bench triad 512
echo "== P2 latencia: 256 MB";                            scripts/prueba.sh p2_latencia "$N" bin/bench latency 262144
echo "== P2 barrido de latencia de 16 KB a 512 MB"
for kb in 16 32 64 128 256 512 1024 2048 4096 8192 16384 32768 65536 131072 262144 524288; do
    CALENTAMIENTO=0 PAUSA=0 scripts/prueba.sh p2_barrido 3 bin/bench latency "$kb"
done
echo "== P3 sostenido: dgemm 2048 durante 15 min";        scripts/sostenido.sh 2048 900
echo "== Terminado en $MAQ. Copia la carpeta resultados/$MAQ y logs/$MAQ a un USB."
