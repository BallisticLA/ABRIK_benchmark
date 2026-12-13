"""Offline tests. Run python3 -B bench/test_paper.py from the repository root."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch

import check_accuracy
import table3 as t

SPARK = t.ROOT / "results" / "20261212-spark"


class PaperTests(unittest.TestCase):
    def test_reference(self):
        tex, notes = t.summarize(SPARK)
        self.assertEqual(tex.count(r"\\"), 5)
        self.assertIn(r"$304$ & $14$ & $1500$ & $4.1\times10^{-6}$ & $90.1$--$93.5$", tex)
        self.assertIn(r"$475$ & $16$ & $2224$", tex)
        self.assertIn("[416, 416, 432, 432, 416]", notes)
        self.assertIn("52.70, 52.70, 32.82, 32.73, 51.00", notes)
        self.assertIn("3.03, 2.79, 3.13, 2.89, 3.07", notes)

    def test_invalid_runs(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "runs"
            shutil.copytree(SPARK, folder)
            path = next(folder.glob("*165908*.csv"))
            original = path.read_text()
            for old, new in [("target_rank: 10", "target_rank: 32"),
                             (", converged\n", ", max_retries\n"), ("304, 1216", "305, 1220"),
                             ("4, adaptive", "3, adaptive"), ("4.68032596e-06", "nan")]:
                with self.subTest(new=new), self.assertRaises(ValueError):
                    path.write_text(original.replace(old, new, 1))
                    t.summarize(folder)
            with self.assertRaises(ValueError):
                path.write_text("\n".join(original.splitlines()[:-1]))
                t.summarize(folder)
            with self.assertRaises(ValueError):
                t.load_case(next((t.ROOT / "results").glob("20260803_150649*.csv")))
            with self.assertRaisesRegex(ValueError, "16 columns"):
                check_accuracy.analyze(next((t.ROOT / "results").glob("20261005_221029*.csv")), 10000)

    def test_runner_replay(self):
        """Replay the four Spark files in a temporary directory, without a cluster."""
        def system(*args):
            if args[0] == "git":
                if args[3] == "status":
                    return ""
                return t.RB if args[2].name == "RandBLAS" else t.RL
            if args[0] == "lscpu" and len(args) == 2:
                return "\n".join(f"{i},{i},{i//32}" for i in range(64))
            return "test 6430"

        def replay(cmd, env, cwd, **kwargs):
            self.assertEqual(cmd[:2], ["numactl", "--interleave=all"])
            self.assertEqual(cmd[3], "double")
            self.assertEqual(cmd[5:7], ["CurlCurl_3.mtx", "10"])
            self.assertEqual(cmd[8:10], ["16", "512"])
            self.assertEqual(cmd[11:15], ["5", "1", "4", "1"])
            self.assertEqual(cmd[10], "512" if cmd[-1] == "2" else "400")
            self.assertEqual(env["RANDLAPACK_GIT_COMMIT"], t.RL)
            self.assertEqual(env["OMP_NUM_THREADS"], "64")
            self.assertEqual(cwd, root)
            key = -int(cmd[7]), float(cmd[-1])
            src, = [p for p in SPARK.glob("*.csv") if t.load_case(p)[0] == key]
            shutil.copy(src, cmd[4])

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "replay"
            matrix = root / t.MATRIX
            matrix.write_text("test")
            with patch.object(t, "MATRIX_SHA", t.sha(matrix)), patch.object(t, "output", system), \
                    patch.object(t.os, "sched_getaffinity", return_value=set(range(64)), create=True), \
                    patch.object(t.subprocess, "run", replay), redirect_stdout(StringIO()):
                t.run(root, Path(t.sys.executable), matrix, target)
                with self.assertRaises(ValueError):
                    t.run(root, Path(t.sys.executable), matrix, target)
            self.assertEqual((target / "table3.tex").read_text(), t.summarize(SPARK)[0])
            self.assertEqual((target / "summary.txt").read_text(), t.summarize(SPARK)[1])
            self.assertEqual(t.summarize(target), t.summarize(SPARK))
            with next(target.glob("*.csv")).open("a") as f:
                f.write("\n")
            with self.assertRaisesRegex(ValueError, "manifest"):
                t.summarize(target)


if __name__ == "__main__":
    unittest.main()
