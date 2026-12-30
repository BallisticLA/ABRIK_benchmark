#!/bin/bash
set -euo pipefail
cd ~/campaign
export LC_ALL=C
date -u
cd sources
curl -fSL --retry 3 -o cmake-3.31.8-linux-x86_64.tar.gz https://github.com/Kitware/CMake/releases/download/v3.31.8/cmake-3.31.8-linux-x86_64.tar.gz
echo '630615d8e98ac33eba7fbe472626dff5c899c85af3c024585ae109166a6909d0  cmake-3.31.8-linux-x86_64.tar.gz' | sha256sum -c -
tar -xzf cmake-3.31.8-linux-x86_64.tar.gz -C ..
../cmake-3.31.8-linux-x86_64/bin/cmake --version
curl -fSL --retry 3 -o gcc-13.4.0.tar.xz https://gcc.gnu.org/pub/gcc/releases/gcc-13.4.0/gcc-13.4.0.tar.xz
echo '9b4b83ecf51ef355b868608b8d257b2fa435c06d2719cb86657a7c2c2a0828ff4ce04e9bac1055bbcad8ed5b4da524cafaef654785e23a50233d95d89201e35f  gcc-13.4.0.tar.xz' | sha512sum -c -
tar -xf gcc-13.4.0.tar.xz
mkdir -p build-gcc && cd build-gcc
../gcc-13.4.0/configure --prefix="$HOME/campaign/gcc-13.4.0" --enable-languages=c,c++,fortran --disable-multilib --disable-bootstrap --disable-werror --enable-threads=posix --enable-shared --enable-checking=release --disable-libsanitizer --with-system-zlib > ../../record/setup/gcc-configure.log 2>&1
date -u
make -j64 > ../gcc-build.log 2>&1 || { tail -60 ../gcc-build.log; exit 1; }
make -j16 install > ../gcc-install.log 2>&1 || { tail -60 ../gcc-install.log; exit 1; }
tail -10 ../gcc-build.log
tail -10 ../gcc-install.log
"$HOME/campaign/gcc-13.4.0/bin/g++" --version
date -u
