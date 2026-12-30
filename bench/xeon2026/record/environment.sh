#!/bin/bash
# Source this on the Linux host inside the campaign working directory.
export LC_ALL=C TZ=UTC
camp="$HOME/campaign"
repo="$camp/ABRIK_benchmark"
rl="$camp/RandLAPACK-abrik-paper"
project="$camp/RandNLA-abrik-paper"
bin="$project/build/benchmark-build"
rec="$camp/record"
data="$camp/data"
out="$rec/results"
gccdir="$camp/gcc-13.4.0"
export PATH="$gccdir/bin:$camp/cmake-3.31.8-linux-x86_64/bin:$PATH"
export CC="$gccdir/bin/gcc" CXX="$gccdir/bin/g++" FC="$gccdir/bin/gfortran"
export MKLROOT="$camp/venv"
export LD_LIBRARY_PATH="$gccdir/lib64:$MKLROOT/lib"
export LIBRARY_PATH="$MKLROOT/lib"
export CMAKE_LIBRARY_PATH="$MKLROOT/lib"
export CMAKE_INCLUDE_PATH="$MKLROOT/include"
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=64
export OMP_PLACES=cores OMP_PROC_BIND=spread OMP_DYNAMIC=FALSE MKL_DYNAMIC=FALSE
export OMP_MAX_ACTIVE_LEVELS=1
unset KMP_AFFINITY GOMP_CPU_AFFINITY MKL_DOMAIN_NUM_THREADS OMP_THREAD_LIMIT
export RANDLAPACK_GIT_COMMIT="$(git -C "$rl" rev-parse HEAD)"
export PYTHONDONTWRITEBYTECODE=1
umask 077
