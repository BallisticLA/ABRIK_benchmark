#!/usr/bin/env bash
# Run on an idle Linux node with gcc, numactl, dmidecode, and util-linux.
# Run as the benchmark user. Only dmidecode needs elevated privileges.
set -euo pipefail
export LC_ALL=C
lscpu
numactl --hardware
free -h
for f in /sys/devices/system/cpu/cpu*/cpufreq/base_frequency; do
    if [[ -r "$f" ]]; then cat "$f"; fi
done | sort | uniq -c | awk '{print $1,"logical CPUs at base",$2,"kHz"}'
priv=()
if (( EUID )); then priv=(sudo); fi
"${priv[@]}" dmidecode -t 17 | awk '
/^Memory Device$/ {print ""; next}
/^[[:space:]]+(Size|Locator|Bank Locator|Type|Speed|Configured Memory Speed|Configured Clock Speed|Rank|Part Number):/ {print}'
tmp=$(mktemp -d)
trap 'rm -f "$tmp/triad.c" "$tmp/triad"; rmdir "$tmp"' EXIT
cat > "$tmp/triad.c" <<'C'
#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
int main(void) {
    const long n = 1L << 27;
    double *a = malloc(n*sizeof(double)), *b = malloc(n*sizeof(double)), *c = malloc(n*sizeof(double));
    if (!a || !b || !c) return 1;
    #pragma omp parallel for schedule(static)
    for (long i=0; i<n; i++) { a[i]=0; b[i]=1; c[i]=2; }
    for (int j=0; j<11; j++) {
        double t=omp_get_wtime();
        #pragma omp parallel for schedule(static)
        for (long i=0; i<n; i++) a[i]=b[i]+0.25*c[i];
        t=omp_get_wtime()-t;
        if (j) printf("triad %d: %.2f GB/s (logical bytes)\n",j,24.0*n/t/1e9);
        double *swap=c; c=b; b=a; a=swap;
    }
    printf("sample %g\n",b[n/2]);
    free(a); free(b); free(c);
}
C
gcc -O3 -march=native -fopenmp "$tmp/triad.c" -o "$tmp/triad"
unset KMP_AFFINITY GOMP_CPU_AFFINITY OMP_THREAD_LIMIT
export OMP_PLACES=cores OMP_PROC_BIND=spread OMP_DYNAMIC=FALSE OMP_NUM_THREADS=64
numactl --interleave=all "$tmp/triad"
