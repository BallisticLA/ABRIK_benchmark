"""Run with ABRIK_SPEED_BIN set to include dense and sparse C++ checks."""
import json
import math
import os
import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import matvecs as mv

EXE = os.environ.get("ABRIK_SPEED_BIN")
ROOT = Path(__file__).resolve().parents[1]


class PlotData(unittest.TestCase):
    def test_inputs(self):
        july = next((ROOT / "results").glob("20260730_122832*.csv"))
        with self.assertRaisesRegex(ValueError, "solver-v1"):
            mv.read(july)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.csv"
            header = ", ".join(mv.COLUMNS)
            body = f"""{header}
0, ABRIK, 4, 128, 132, 1e-6, 300, 10, budget
1, ABRIK, 4, 128, 130, 1e-3, 100, 10, rank_deficient
0, RSVD, 32, 128, 256, 1e-2, 600, 10, done
0, Spectra, 0, 128, 120, 1e-8, 450, 10, done
"""
            path.write_text(body)
            with self.assertRaisesRegex(ValueError, "solver-v1"):
                mv.read(path)
            path.write_text(mv.MARKER + "\n" + body)
            top, bottom = mv.curves(mv.read(path))
            self.assertEqual(top["ABRIK", 4], [(130, 3), (132, 6)])
            self.assertEqual(top["Spectra", 0], [(120, 8)])
            self.assertEqual(top["RSVD", 32], [(256, 2)])
            self.assertEqual(bottom["ABRIK", 4], [(0.0001, -math.log10((1e-3 + 1e-6) / 2))])
            for bad in [body.replace("132,", "0,"), body.replace("120,", "119,"),
                        body.replace("actual_matvecs", "count"), body + body.splitlines()[-1]]:
                path.write_text(mv.MARKER + "\n" + bad)
                with self.assertRaises(ValueError):
                    mv.read(path)


@unittest.skipUnless(EXE, "set ABRIK_SPEED_BIN to the patched executable")
class Driver(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                        VECLIB_MAXIMUM_THREADS="1", RANDLAPACK_GIT_COMMIT=mv.RL)

    def dense(self, name, m, n, rank=None):
        rng = random.Random(22)
        with (self.root / name).open("wb") as f:
            f.write(struct.pack("qq", m, n))
            for j in range(n):
                for _ in range(m):
                    f.write(struct.pack("d", rng.gauss(0, 1) if rank is None or j < rank else 0.))

    def execute(self, name):
        out = self.root / (name + ".out")
        out.mkdir()
        subprocess.run([str(Path(EXE).resolve()), "double", str(out), name,
                        "10", "0", "128", "2", "4", "4", "8", "16", "32"],
                       check=True, env=self.env, cwd=self.root, stdout=subprocess.DEVNULL)
        path, = out.glob("*.csv")
        return mv.read(path)

    def test_full_width(self):
        self.dense("tall.bin", 180, 145)
        self.dense("wide.bin", 145, 180)
        with (self.root / "sparse.mtx").open("w") as f:
            print("%%MatrixMarket matrix coordinate real general\n180 180 359", file=f)
            for i in range(1, 181):
                print(i, i, 0.2 + i / 180, file=f)
                if i > 1:
                    print(i, i - 1, 0.01, file=f)
        for name in ("tall.bin", "wide.bin", "sparse.mtx"):
            rows = self.execute(name)
            for run in range(2):
                for budget in [4, 8, 16, 32, 64, 128]:
                    for b in mv.BLOCKS:
                        if b <= budget:
                            self.assertEqual(rows["ABRIK", b, budget, run][0], budget + b)
                    self.assertEqual(rows["RSVD", 32, budget, run][0], 2 * budget)
                # With no breakdown, the initial 21-vector Lanczos factorization
                # takes 22 Gram calls. Three restarts add 33, then recover 10 vectors.
                self.assertEqual(rows["Spectra", 0, 128, run][0], 2 * (22 + 33) + 10)
                self.assertEqual(rows["Spectra", 0, 4, run][0], 2 * 12 + 10)

    def test_rank_loss(self):
        self.dense("rank.bin", 128, 128, rank=6)
        rows = self.execute("rank.bin")
        # Four blocks of four bring the basis up to rank six. Roundoff
        # determines whether the norm test stops BK here or BK applies the
        # operator to the two surviving columns before it detects breakdown.
        for run in range(2):
            count, _, _, k, status = rows["ABRIK", 4, 16, run]
            self.assertIn((count, k, status), [(16, 6, "norm_converged"),
                                               (18, 6, "rank_deficient")])

    def test_launcher(self):
        self.dense("test.bin", 180, 180)
        # Keep the real driver and CLI. Only replace Linux affinity and numactl.
        launch = subprocess.run
        def local(cmd, **kwargs):
            self.assertEqual(cmd[:2], ["numactl", "--interleave=all"])
            return launch(cmd[2:], **kwargs)

        root = self.root / "results"
        with patch.dict(mv.CASES, tiny=("test.bin", 180, 128)), \
                patch.object(mv, "xeon_environment", return_value=(self.env, {})), \
                patch.object(subprocess, "run", local):
            mv.run(Path(EXE), self.root, root, ["tiny"])
            case = root / "tiny"
            path, = case.glob("*.csv")
            self.assertEqual(json.loads((case / "manifest.json").read_text())["csv_sha256"], mv.sha(path))
            with self.assertRaises(ValueError):
                mv.run(Path(EXE), self.root, root, ["tiny"])
            path.write_text("\n".join(path.read_text().splitlines()[:-1]))
            with self.assertRaisesRegex(ValueError, "missing"):
                mv.check_case(path, "tiny")


if __name__ == "__main__":
    unittest.main()
