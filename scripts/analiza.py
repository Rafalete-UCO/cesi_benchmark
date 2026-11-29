#!/usr/bin/env python3
"""analiza.py - Resume y compara los resultados del portatil y de la torre.

Uso (desde ~/cesi, con las carpetas resultados/portatil y resultados/torre ya juntas):
    python3 scripts/analiza.py

Genera en la carpeta analisis/:
    resumen.csv              una fila por prueba, maquina y metrica (media, IC95, CV...)
    comparacion.csv          tests estadisticos portatil vs torre (Welch, Mann-Whitney, speedup)
    tema5_pareado.txt        test t pareado entre k cargas, como en el Tema 5 (si existe p1b_cargas)
    sostenido.csv            caida de rendimiento, temperatura y potencia (si existe p3_sostenido)
    datos_y_resumen.xlsx     ANEXO: datos en bruto + resumenes, una hoja por prueba
    *.png                    graficas para la memoria
"""
import glob, os
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

MAQUINAS = ["portatil", "torre"]
ALFA = 0.05
OUT = "analisis"
os.makedirs(OUT, exist_ok=True)

# Metricas de cada prueba: columna del CSV -> (nombre para la memoria, "menor" o "mayor" es mejor)
PRUEBAS = {
    "p1_cpu":      {"tiempo_s": ("Tiempo DGEMM (s)", "menor"),
                    "energia_J": ("Energia paquete CPU (J)", "menor"),
                    "ipc": ("IPC (instrucciones/ciclo)", "mayor")},
    "p1_cpu_1hilo": {"tiempo_s": ("Tiempo DGEMM 1 hilo (s)", "menor"),
                    "energia_J": ("Energia paquete CPU (J)", "menor"),
                    "ipc": ("IPC (instrucciones/ciclo)", "mayor")},
    "p2_triad":    {"valor": ("Ancho de banda triada (MB/s)", "mayor"),
                    "energia_J": ("Energia paquete CPU (J)", "menor")},
    "p2_latencia": {"valor": ("Latencia memoria (ns)", "menor")},
    "p4_disco":    {"seq_lectura_MBs": ("Lectura secuencial 1M Q8 (MB/s)", "mayor"),
                    "iops_4k_q32": ("IOPS aleatorias 4K Q32", "mayor"),
                    "lat_p99_4k_q1_us": ("Latencia p99 4K Q1 (us)", "menor")},
    "p5_red":      {"tcp_Mbits": ("Throughput TCP (Mbit/s)", "mayor"),
                    "ping_ms": ("Latencia ping (ms)", "menor"),
                    "jitter_udp_ms": ("Jitter UDP (ms)", "menor")},
    "p5_ia":       {"prompt_tok_s": ("Procesado del prompt (tokens/s)", "mayor"),
                    "gen_tok_s": ("Generacion (tokens/s)", "mayor"),
                    "energia_J": ("Energia paquete CPU (J)", "menor")},
}


def cargar(prueba):
    """Lee el CSV de la prueba de las dos maquinas. Devuelve None si falta alguno."""
    partes = []
    for m in MAQUINAS:
        f = f"resultados/{m}/{prueba}.csv"
        if not os.path.exists(f):
            return None
        d = pd.read_csv(f)
        d["maquina"] = m
        partes.append(d)
    return pd.concat(partes, ignore_index=True)


def resumen_muestra(x):
    """Media, mediana, desviacion, CV e IC95 de la media con la t de Student (Tema 5)."""
    n = len(x)
    media, sd = x.mean(), x.std(ddof=1)
    t = stats.t.ppf(1 - ALFA / 2, n - 1)
    h = t * sd / np.sqrt(n)
    return {"n_validas": n, "media": media, "mediana": x.median(), "desv_tipica": sd,
            "CV_%": 100 * sd / media, "IC95_inf": media - h, "IC95_sup": media + h,
            "IC95_±%": 100 * h / media, "minimo": x.min(), "maximo": x.max(),
            "shapiro_p": stats.shapiro(x).pvalue if n >= 3 else np.nan}


def comparar(a, b, mejor):
    """Portatil (a) frente a torre (b): Welch, Mann-Whitney y cociente de medias con IC bootstrap."""
    w = stats.ttest_ind(a, b, equal_var=False)
    ic = w.confidence_interval(1 - ALFA)
    mw = stats.mannwhitneyu(a, b)
    # Speedup de la torre: cuantas veces mejor es la torre que el portatil
    if mejor == "menor":
        stat = lambda x, y: np.mean(x) / np.mean(y)   # tiempo portatil / tiempo torre
    else:
        stat = lambda x, y: np.mean(y) / np.mean(x)   # rendimiento torre / rendimiento portatil
    bs = stats.bootstrap((a, b), stat, vectorized=False, n_resamples=5000,
                         confidence_level=1 - ALFA, random_state=1)
    return {"diferencia_medias": a.mean() - b.mean(), "IC95_dif_inf": ic.low, "IC95_dif_sup": ic.high,
            "welch_t": w.statistic, "welch_gl": w.df, "welch_p": w.pvalue,
            "mannwhitney_p": mw.pvalue, "speedup_torre": stat(a, b),
            "speedup_IC95_inf": bs.confidence_interval.low, "speedup_IC95_sup": bs.confidence_interval.high,
            "significativo_5%": "SI" if w.pvalue < ALFA else "NO"}


def tasas(d):
    """Porcentaje de ejecuciones VALID / INVALID / NO_RESULT por maquina."""
    t = pd.crosstab(d["maquina"], d["estado"], normalize="index") * 100
    for e in ["VALID", "INVALID", "NO_RESULT"]:
        if e not in t:
            t[e] = 0.0
    return t[["VALID", "INVALID", "NO_RESULT"]].round(1)


filas_resumen, filas_comp, hojas = [], [], {}

for prueba, metricas in PRUEBAS.items():
    d = cargar(prueba)
    if d is None:
        print(f"- {prueba}: falta el CSV de alguna maquina, se omite")
        continue
    hojas[prueba] = d
    tv = tasas(d)
    validos = d[d["estado"] == "VALID"]
    cols = [c for c in metricas if c in d and validos[c].notna().sum() > 0]
    fig, ejes = plt.subplots(1, len(cols), figsize=(4.2 * len(cols), 4))
    ejes = np.atleast_1d(ejes)
    for eje, col in zip(ejes, cols):
        nombre, mejor = metricas[col]
        muestras = {}
        for m in MAQUINAS:
            x = validos.loc[validos["maquina"] == m, col].dropna().astype(float)
            muestras[m] = x
            fila = {"prueba": prueba, "metrica": nombre, "mejor_si": mejor, "maquina": m,
                    "n_total": int((d["maquina"] == m).sum())}
            fila.update({f"%{k}": v for k, v in tv.loc[m].items()})
            fila.update(resumen_muestra(x))
            filas_resumen.append(fila)
        if all(len(muestras[m]) >= 3 for m in MAQUINAS):
            c = {"prueba": prueba, "metrica": nombre, "mejor_si": mejor}
            c.update(comparar(muestras["portatil"].values, muestras["torre"].values, mejor))
            filas_comp.append(c)
        eje.boxplot([muestras[m] for m in MAQUINAS])
        eje.set_xticks([1, 2], ["Portatil", "Torre"])
        eje.set_title(nombre, fontsize=9)
        eje.grid(axis="y", alpha=0.3)
    fig.suptitle(f"{prueba}: distribucion de las ejecuciones validas")
    fig.tight_layout()
    fig.savefig(f"{OUT}/{prueba}_cajas.png", dpi=150)
    plt.close(fig)

    # Valor frente al numero de ejecucion: deja ver calentamiento o deriva termica
    col = cols[0]
    fig, eje = plt.subplots(figsize=(7, 3.5))
    for m in MAQUINAS:
        s = validos[validos["maquina"] == m]
        eje.plot(s["ejecucion"], s[col], marker="o", ms=3, label=m)
    eje.set_xlabel("Ejecucion"); eje.set_ylabel(metricas[col][0]); eje.legend(); eje.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{OUT}/{prueba}_ejecuciones.png", dpi=150); plt.close(fig)
    print(f"+ {prueba}: {len(cols)} metricas analizadas")

resumen = pd.DataFrame(filas_resumen)
comp = pd.DataFrame(filas_comp)
resumen.round(4).to_csv(f"{OUT}/resumen.csv", index=False)
comp.round(6).to_csv(f"{OUT}/comparacion.csv", index=False)

# ---------- Tema 5: test t pareado entre k cargas distintas ----------
d = cargar("p1b_cargas")
if d is not None:
    hojas["p1b_cargas"] = d
    v = d[d["estado"] == "VALID"]
    medias = v.pivot_table(index="parametro", columns="maquina", values="tiempo_s", aggfunc="mean")
    di = medias["portatil"] - medias["torre"]
    n = len(di)
    dm, s = di.mean(), di.std(ddof=1)
    texp = dm / (s / np.sqrt(n))
    p = 2 * stats.t.sf(abs(texp), n - 1)
    tcrit = stats.t.ppf(1 - ALFA / 2, n - 1)
    ratios = medias["portatil"] / medias["torre"]
    with open(f"{OUT}/tema5_pareado.txt", "w") as f:
        f.write("Test t pareado (Tema 5): tiempo medio por carga, d_i = t_portatil - t_torre\n\n")
        f.write(medias.assign(d_i=di, ratio=ratios).round(4).to_string() + "\n\n")
        f.write(f"n = {n}   d_media = {dm:.4f} s   s = {s:.4f} s\n")
        f.write(f"t_exp = {texp:.3f}   t_(alfa/2, n-1) = {tcrit:.3f}   p-valor = {p:.4f}\n")
        f.write(f"IC95 de d_real = [{dm - tcrit*s/np.sqrt(n):.4f}, {dm + tcrit*s/np.sqrt(n):.4f}] s\n")
        f.write("Diferencia significativa al 95 %: " + ("SI" if p < ALFA else "NO") + "\n")
        f.write(f"Media geometrica de los ratios (t_portatil / t_torre) = {stats.gmean(ratios):.3f}\n")
    print("+ p1b_cargas: test pareado en analisis/tema5_pareado.txt")

# ---------- Barrido de latencia: escalones de la jerarquia de memoria ----------
d = cargar("p2_barrido")
if d is not None:
    hojas["p2_barrido"] = d
    fig, eje = plt.subplots(figsize=(7, 4))
    for m in MAQUINAS:
        s = d[(d["maquina"] == m) & (d["estado"] == "VALID")].groupby("parametro")["valor"].median()
        eje.plot(s.index, s.values, marker="o", label=m)
    eje.set_xscale("log", base=2); eje.set_yscale("log")
    eje.set_xlabel("Tamano del bloque recorrido (KB)"); eje.set_ylabel("Latencia por acceso (ns)")
    eje.set_title("Latencia frente a tamano: escalones L1, L2, L3 y RAM"); eje.legend(); eje.grid(alpha=0.3, which="both")
    fig.tight_layout(); fig.savefig(f"{OUT}/p2_barrido_latencia.png", dpi=150); plt.close(fig)
    print("+ p2_barrido: grafica de la jerarquia de memoria")

# ---------- Prueba 3: rendimiento sostenido ----------
d = cargar("p3_sostenido")
if d is not None:
    hojas["p3_sostenido"] = d
    filas, fig, ejes = [], *plt.subplots(3, 1, figsize=(8, 8), sharex=True)
    for m in MAQUINAS:
        s = d[(d["maquina"] == m) & (d["estado"] == "VALID")]
        mon_f = f"logs/{m}/p3_sostenido_monitor.csv"
        mon = pd.read_csv(mon_f) if os.path.exists(mon_f) else pd.DataFrame()
        rafaga = s[s["segundos"] <= 60]["gflops"]
        fin = s[s["segundos"] >= s["segundos"].max() - 300]["gflops"]
        fila = {"maquina": m, "gflops_rafaga_1er_min": rafaga.mean(), "gflops_ultimos_5_min": fin.mean(),
                "caida_%": 100 * (1 - fin.mean() / rafaga.mean())}
        if not mon.empty:
            hojas[f"p3_monitor_{m}"] = mon
            fila["temp_max_C"] = mon["temp_max_C"].max()
            fila["potencia_media_W"] = mon["potencia_W"].mean()
            fila["mhz_medio_ultimos_5_min"] = mon[mon["segundos"] >= mon["segundos"].max() - 300]["mhz_media"].mean()
            ejes[1].plot(mon["segundos"], mon["mhz_media"], label=m)
            ejes[2].plot(mon["segundos"], mon["temp_max_C"], label=m)
        filas.append(fila)
        ejes[0].plot(s["segundos"], s["gflops"], ".", ms=3, label=m)
    for eje, et in zip(ejes, ["GFLOPS", "Frecuencia media (MHz)", "Temperatura max. (°C)"]):
        eje.set_ylabel(et); eje.grid(alpha=0.3); eje.legend()
    ejes[2].set_xlabel("Tiempo desde el inicio (s)")
    fig.suptitle("Prueba 3: rendimiento, frecuencia y temperatura durante la carga sostenida")
    fig.tight_layout(); fig.savefig(f"{OUT}/p3_sostenido.png", dpi=150); plt.close(fig)
    fin_m = {m: d[(d["maquina"] == m) & (d["estado"] == "VALID")] for m in MAQUINAS}
    fin_m = {m: x[x["segundos"] >= x["segundos"].max() - 300]["gflops"].values for m, x in fin_m.items()}
    if all(len(v) >= 3 for v in fin_m.values()):
        w = stats.ttest_ind(fin_m["portatil"], fin_m["torre"], equal_var=False)
        for f_ in filas:
            f_["welch_p_gflops_ultimos_5_min"] = w.pvalue
    pd.DataFrame(filas).round(4).to_csv(f"{OUT}/sostenido.csv", index=False)
    print("+ p3_sostenido: analisis/sostenido.csv y p3_sostenido.png")

# ---------- ANOVA si hay una tercera configuracion (p. ej. resultados/portatil_bateria) ----------
extra = [os.path.basename(c) for c in glob.glob("resultados/*") if os.path.basename(c) not in MAQUINAS]
lineas = []
for conf in extra:
    for prueba, metricas in PRUEBAS.items():
        fs = {m: f"resultados/{m}/{prueba}.csv" for m in MAQUINAS + [conf]}
        if not all(os.path.exists(f) for f in fs.values()):
            continue
        for col, (nombre, mejor) in metricas.items():
            grupos = {m: pd.read_csv(f).query("estado == 'VALID'")[col].dropna().values for m, f in fs.items()}
            if any(len(g) < 3 for g in grupos.values()):
                continue
            a = stats.f_oneway(*grupos.values())
            tk = stats.tukey_hsd(*grupos.values())
            lineas.append(f"{prueba} - {nombre}: ANOVA F = {a.statistic:.3f}, p = {a.pvalue:.4g}")
            lineas.append(f"  medias: " + ", ".join(f"{m} = {g.mean():.4g}" for m, g in grupos.items()))
            lineas.append("  Tukey HSD (orden: " + ", ".join(grupos) + ")\n" + str(tk) + "\n")
if lineas:
    open(f"{OUT}/anova.txt", "w").write("\n".join(lineas))
    print("+ ANOVA con", ", ".join(extra), "en analisis/anova.txt")

# ---------- Anexo: hoja de calculo con datos en bruto y resumenes ----------
with pd.ExcelWriter(f"{OUT}/datos_y_resumen.xlsx") as xl:
    resumen.round(4).to_excel(xl, sheet_name="resumen", index=False)
    comp.round(6).to_excel(xl, sheet_name="comparacion", index=False)
    for nombre, hoja in hojas.items():
        hoja.to_excel(xl, sheet_name=nombre[:31], index=False)

pd.set_option("display.width", 200)
if not comp.empty:
    print("\nComparacion portatil vs torre (speedup > 1 = la torre es mejor):")
    print(comp[["prueba", "metrica", "welch_p", "speedup_torre", "speedup_IC95_inf",
                "speedup_IC95_sup", "significativo_5%"]].round(4).to_string(index=False))
print(f"\nTodo guardado en la carpeta {OUT}/")
