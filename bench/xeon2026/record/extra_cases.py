"""Exact additional cases approved after launch. No competing benchmarks."""
DENSE = {
    'mat1': ('ABRIK_test_mat1.bin', 10000),
    'mat6': ('ABRIK_test_mat6.bin', 10000),
    'clustered': ('ABRIK_test_wishart_10k.bin', 10000),
    'curlcurl0': ('ABRIK_test_cc0_dense.bin', 11083),
}
CC3 = 'CurlCurl_3.mtx'
BREAK = 'ABRIK_runtime_breakdown'
SWEEP = 'ABRIK_adaptive_hard'
SPECTRUM = 'export_spectrum'
TIMERS = ('allocation_t get_factors_t ungqr_t reorth_t qr_t gemm_A_t '
          'main_loop_t sketching_t r_cpy_t s_cpy_t norm_t t_rest total_t').split()
CASES = {}


def breakdown(name, matrix, b, repeats):
    counts = [2**i for i in range(1, 11) if b*2**i <= 4096]
    CASES['breakdown-'+name] = (BREAK, matrix, [repeats, 1, len(counts), b, *counts, 1, 0])


for name in ('mat1', 'mat6'):
    breakdown(name, DENSE[name][0], 16, 9)
for name,(matrix,order) in DENSE.items():
    CASES['spectrum-'+name] = (SPECTRUM, matrix, [order])
for b in (4, 8, 16, 32):
    breakdown('cc3-b'+str(b), CC3, b, 6)
for e in (5,10):
    # Same grid as August. This unmodified program also emits an adaptive control for each seed.
    CASES['sweep-'+str(e)] = (SWEEP, CC3, [10, -e, 16, 16, 1024, 5, 1, 4, 1, 2])


def arguments(label, destination):
    exe, matrix, params = CASES[label]
    if exe == SPECTRUM:
        return [matrix, str(params[0]), str(destination / 'values.csv')]
    return ['double', str(destination), matrix, *map(str, params)]
