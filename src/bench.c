/* bench.c - Benchmark propio CESI (CPU y memoria)
 * Compilar: gcc -O2 -fopenmp src/bench.c -o bin/bench -lm
 * Uso:
 *   bin/bench dgemm   <n>      multiplicacion de matrices n x n (CPU)
 *   bin/bench triad   <MB>     a = b + s*c, MB por array (ancho de banda)
 *   bin/bench latency <KB>     recorrido aleatorio de punteros (latencia)
 * Salida (una linea CSV): prueba,parametro,tiempo_s,valor,unidad,estado
 * Codigo de salida: 0 = VALID, 1 = INVALID, 2 = NO_RESULT
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>

static double ahora(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

static int fin(const char *prueba, long param, double t, double valor,
               const char *unidad, int ok) {
    const char *estado = ok ? "VALID" : "INVALID";
    printf("%s,%ld,%.6f,%.3f,%s,%s\n", prueba, param, t, valor, unidad, estado);
    return ok ? 0 : 1;
}

static int sin_resultado(const char *prueba, long param) {
    printf("%s,%ld,,,,NO_RESULT\n", prueba, param);
    return 2;
}

/* ---------- P1: CPU (multiplicacion de matrices, idea de Linpack) ---------- */
static int dgemm(long n) {
    double *A = malloc(sizeof(double) * n * n);
    double *B = malloc(sizeof(double) * n * n);
    double *C = calloc((size_t)n * n, sizeof(double));
    if (!A || !B || !C) return sin_resultado("dgemm", n);
    for (long i = 0; i < n * n; i++) { A[i] = 1.0; B[i] = 2.0; }

    double t0 = ahora();
    #pragma omp parallel for schedule(static)
    for (long i = 0; i < n; i++)
        for (long k = 0; k < n; k++) {
            double a = A[i * n + k];
            for (long j = 0; j < n; j++)
                C[i * n + j] += a * B[k * n + j];
        }
    double t = ahora() - t0;

    /* Validacion: cada C[i][j] debe valer exactamente 2n */
    int ok = 1;
    for (long i = 0; i < n * n; i++)
        if (C[i] != 2.0 * n) { ok = 0; break; }
    double gflops = 2.0 * n * n * (double)n / (t * 1e9);
    free(A); free(B); free(C);
    return fin("dgemm", n, t, gflops, "GFLOPS", ok);
}

/* ---------- P2a: ancho de banda (triada de STREAM) ---------- */
static int triad(long mb) {
    long n = mb * 1024L * 1024L / sizeof(double);
    double *a = malloc(sizeof(double) * n);
    double *b = malloc(sizeof(double) * n);
    double *c = malloc(sizeof(double) * n);
    if (!a || !b || !c) return sin_resultado("triad", mb);
    const double s = 3.0;
    #pragma omp parallel for schedule(static)
    for (long i = 0; i < n; i++) { a[i] = 0.0; b[i] = 1.0; c[i] = 2.0; }

    double mejor = 1e30, total0 = ahora();
    for (int rep = 0; rep < 10; rep++) {          /* 10 repeticiones, la mejor */
        double t0 = ahora();
        #pragma omp parallel for schedule(static)
        for (long i = 0; i < n; i++) a[i] = b[i] + s * c[i];
        double t = ahora() - t0;
        if (t < mejor) mejor = t;
    }
    double total = ahora() - total0;

    int ok = 1;                                   /* a[i] debe valer 1 + 3*2 = 7 */
    for (long i = 0; i < n; i += 4096) if (a[i] != 7.0) { ok = 0; break; }
    if (a[n - 1] != 7.0) ok = 0;
    double mbs = 3.0 * sizeof(double) * n / mejor / 1e6;  /* 24 bytes/elemento */
    free(a); free(b); free(c);
    return fin("triad", mb, total, mbs, "MB/s", ok);
}

/* ---------- P2b: latencia de memoria (pointer chasing) ---------- */
static int latency(long kb) {
    long n = kb * 1024L / sizeof(size_t);
    size_t *p = malloc(sizeof(size_t) * n);
    if (!p) return sin_resultado("latency", kb);
    /* Ciclo aleatorio unico (algoritmo de Sattolo) */
    for (long i = 0; i < n; i++) p[i] = i;
    srand(12345);
    for (long i = n - 1; i > 0; i--) {
        long j = (((long)rand() << 16) ^ rand()) % i;
        size_t tmp = p[i]; p[i] = p[j]; p[j] = tmp;
    }
    /* recorre el ciclo completo las veces necesarias para ~20 millones de saltos */
    long vueltas = 20000000L / n; if (vueltas < 1) vueltas = 1;
    long pasos = vueltas * n;
    size_t x = 0;
    double t0 = ahora();
    for (long i = 0; i < pasos; i++) x = p[x];
    double t = ahora() - t0;

    int ok = (x == 0);                    /* tras vueltas completas se vuelve al 0 */
    double ns = t / pasos * 1e9;
    free(p);
    return fin("latency", kb, t, ns, "ns", ok);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Uso: %s dgemm <n> | triad <MB> | latency <KB>\n", argv[0]);
        return 2;
    }
    long param = atol(argv[2]);
    if (strcmp(argv[1], "dgemm") == 0)   return dgemm(param);
    if (strcmp(argv[1], "triad") == 0)   return triad(param);
    if (strcmp(argv[1], "latency") == 0) return latency(param);
    fprintf(stderr, "Prueba desconocida: %s\n", argv[1]);
    return 2;
}
