#!/usr/bin/env bash
# registra_hw.sh - Guarda la configuracion HW y SW de la maquina (seccion "Definicion del sistema").
# Uso:  sudo -E scripts/registra_hw.sh       Resultado: resultados/$MAQ/hardware.txt
: "${MAQ:?Define antes la maquina: export MAQ=portatil  (o torre)}"
mkdir -p "resultados/$MAQ"
OUT="resultados/$MAQ/hardware.txt"
{
  echo "===== Maquina: $MAQ   Fecha: $(date)"
  echo "===== CPU";              lscpu
  echo "===== Caches";           lscpu -C 2>/dev/null
  echo "===== Memoria";          free -h; dmidecode -t memory 2>/dev/null | grep -E "Size|Speed|Type:|Manufacturer|Part" | grep -v "No Module"
  echo "===== Discos";           lsblk -d -o NAME,MODEL,SIZE,ROTA,TRAN
  echo "===== GPU";              lspci | grep -iE "vga|3d|display"
  echo "===== Red";              ip -br link; for i in $(ls /sys/class/net | grep -v lo); do echo "--- $i"; ethtool "$i" 2>/dev/null | grep -E "Speed|Duplex"; done
  echo "===== Sistema";          uname -a; cat /etc/os-release | head -n 4
  echo "===== Compilador";       gcc --version | head -n 1
  echo "===== Gobernador y frecuencias"; cpupower frequency-info 2>/dev/null | head -n 25
  echo "===== Turbo (0 = activado, 1 = desactivado; solo Intel)"; cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null
  echo "===== Perfil de energia";  powerprofilesctl get 2>/dev/null
  echo "===== Alimentacion";        cat /sys/class/power_supply/*/online 2>/dev/null | head -n 1 | sed 's/1/Cargador conectado/;s/0/BATERIA/'
} > "$OUT" 2>&1
echo "Guardado en $OUT"
