#!/bin/bash
set -euo pipefail
cd ~/campaign
export LC_ALL=C
date -u
cp archives/inputs.sha256 archives/probe.sh record/setup/
(
  cd archives
  sha256sum *.zip *.tar.gz *.bin probe.sh inputs.sha256
) >record/setup/archives.sha256
for mat in mat1 mat6 wishart_10k; do
  f="ABRIK_test_$mat"
  test "$(unzip -Z1 archives/$f.zip)" = "$f.bin"
  unzip -p "archives/$f.zip" "$f.bin" > "data/$f.bin"
done
for i in 0 2 3 4; do
  f="CurlCurl_$i"
  tar xOfz "archives/$f.tar.gz" "$f/$f.mtx" > "data/$f.mtx"
done
ln archives/ABRIK_test_cc0_dense.bin data/
(cd data; sha256sum -c ../record/setup/inputs.sha256) | tee record/setup/input-check.txt
python3 - <<'PY' | tee record/setup/input-sizes.txt
import pathlib,struct
for p in sorted(pathlib.Path('data').iterdir()):
    with p.open('rb') as f:
        if p.suffix=='.bin':
            n,m=struct.unpack('<qq',f.read(16))
            assert n==m==(11083 if 'cc0' in p.name else 10000)
            assert p.stat().st_size==16+8*n*m
            print(p.name,n,m,p.stat().st_size,'bytes')
        else:
            header=f.readline().strip().decode()
            m,n,entries=map(int,next(s for s in f if not s.startswith(b'%')).split())
            assert m==n=={0:11083,2:806529,3:1219574,4:2380515}[int(p.stem[-1])]
            print(p.name,m,n,entries,header)
PY
date -u
