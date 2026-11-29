#!/usr/bin/env python3
"""parsea.py - Convierte la salida JSON de fio, iperf3 y llama-bench en una fila CSV.
Lo llaman disco.sh, red.sh e ia.sh; no hace falta usarlo a mano."""
import json, sys

def fio(fichero):
    d = json.load(open(fichero))
    j = {job["jobname"]: job for job in d["jobs"]}
    seq = j["seq1m_q8t1_read"]["read"]["bw"] / 1024 * 1.048576       # KiB/s -> MB/s
    iops = j["rnd4k_q32t1_read"]["read"]["iops"]
    p99 = j["rnd4k_q1t1_read"]["read"]["clat_ns"]["percentile"]["99.000000"] / 1000  # ns -> us
    return [f"{seq:.1f}", f"{iops:.0f}", f"{p99:.1f}"]

def iperf(tcp, udp):
    t = json.load(open(tcp)); u = json.load(open(udp))
    mbps = t["end"]["sum_received"]["bits_per_second"] / 1e6
    return [f"{mbps:.1f}", f'{u["end"]["sum"]["jitter_ms"]:.3f}', f'{u["end"]["sum"]["lost_percent"]:.3f}']

def llama(fichero):
    d = json.load(open(fichero))
    pp = next(r["avg_ts"] for r in d if r["n_prompt"] > 0 and r["n_gen"] == 0)
    tg = next(r["avg_ts"] for r in d if r["n_gen"] > 0 and r["n_prompt"] == 0)
    return [f"{pp:.2f}", f"{tg:.2f}"]

if __name__ == "__main__":
    tipo, *ficheros = sys.argv[1:]
    try:
        print(",".join({"fio": fio, "iperf": iperf, "llama": llama}[tipo](*ficheros)) + ",VALID")
    except Exception:
        vacios = {"fio": 3, "iperf": 3, "llama": 2}[tipo]
        print("," * vacios + "NO_RESULT")   # salida vacia o incompleta
