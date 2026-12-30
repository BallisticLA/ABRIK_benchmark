#!/bin/bash
set -euo pipefail
cd ~/campaign
export LC_ALL=C PIP_DISABLE_PIP_VERSION_CHECK=1
date -u
mkdir -p sources/wheels
venv/bin/pip download --only-binary=:all: -d sources/wheels mkl-devel==2025.3.0 intel-openmp==2025.3.0 tbb==2022.3.0
(cd sources/wheels; sha256sum *.whl) >record/setup/wheels.sha256
venv/bin/pip install --no-index --find-links sources/wheels mkl-devel==2025.3.0 intel-openmp==2025.3.0 tbb==2022.3.0
venv/bin/pip freeze | tee record/setup/wheels.txt
ls -lh venv/lib/libmkl_{core,intel_ilp64,gnu_thread}* venv/include/mkl_version.h
for f in venv/lib/libmkl_*.so.2; do if ! test -e "$f" ; then exit 1; fi; if ! test -e "$(dirname "$f")/$(basename "$f" .2)" ; then ln -s "$(basename "$f")" "$(dirname "$f")/$(basename "$f" .2)"; fi; done
grep -E 'MAJOR|MINOR|UPDATE|__INTEL_MKL' venv/include/mkl_version.h
date -u
