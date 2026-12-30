"""Verify the seven Xeon inputs and the sparse source for the dense CurlCurl_0.

Pass the directory containing the .mtx files and dense binaries. For the
three order-10,000 matrices a single-member ZIP also works. The uncompressed
bytes are checked in either case. No extraction or write access is needed.
"""

import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import struct
from zipfile import ZipFile

SETUP = Path(__file__).resolve().parents[2] / "results/20261228-xeon/setup"


def require(ok, text):
    if not ok:
        raise ValueError(text)


def verify(f, expected, name):
    digest = sha256()
    for block in iter(lambda: f.read(2**20), b""):
        digest.update(block)
    require(digest.hexdigest() == expected, name)
    print(name, expected, "OK")


def check_inputs(data):
    for line in (SETUP / "inputs.sha256").read_text().splitlines():
        expected, name = line.split()
        path = data / name
        if not path.exists() and name.endswith(".bin") and "cc0" not in name:
            with ZipFile(path.with_suffix(".zip")) as z:
                require(
                    z.namelist() == [name] and z.getinfo(name).file_size == 800000016, name + " archive"
                )
                with z.open(name) as f:
                    require(struct.unpack("<qq", f.read(16)) == (10000, 10000), name + " dimensions")
                with z.open(name) as f:
                    verify(f, expected, name)
        else:
            with path.open("rb") as f:
                verify(f, expected, name)

    # Independently expand the symmetric Matrix Market entries one row at a time.
    # All nonzeros and every implied zero are compared, without replacing the binary.
    rows = defaultdict(dict)
    with (data / "CurlCurl_0.mtx").open() as f:
        require(f.readline().strip() == "%%MatrixMarket matrix coordinate real symmetric", "format")
        m, n, k = map(int, next(x for x in f if not x.startswith("%")).split())
        require(m == n == 11083, "CurlCurl_0 dimensions")
        entries = 0
        for line in f:
            if not line.strip() or line.startswith("%"):
                continue
            i, j, v = line.split()
            i, j = int(i) - 1, int(j) - 1
            require(0 <= j <= i < m and j not in rows[i], "expected lower triangular unique coordinates")
            rows[i][j] = rows[j][i] = float(v)
            entries += 1
        require(entries == k, "entry count")
    with (data / "ABRIK_test_cc0_dense.bin").open("rb") as f:
        require(struct.unpack("<qq", f.read(16)) == (m, n), "binary dimensions")
        for i in range(m):
            ref = bytearray(n * 8)
            for j, v in rows[i].items():
                struct.pack_into("<d", ref, j * 8, v)
            require(f.read(n * 8) == ref, f"CurlCurl_0 row {i + 1}")
        require(not f.read(1), "trailing data")
    print(f"CurlCurl_0 matches all {m * n} entries of the symmetric expansion.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    check_inputs(parser.parse_args().data)
