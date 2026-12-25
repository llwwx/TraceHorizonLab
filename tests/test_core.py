import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tracehorizonlab import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"
GOOD = json.loads((ROOT / "clean.json").read_text(encoding="utf-8"))
BAD = json.loads((ROOT / "flagged.json").read_text(encoding="utf-8"))


class AcceptanceTest(unittest.TestCase):
    def test_positive(self):
        self.assertTrue(analyze(GOOD, ROOT)["ok"])

    def test_negative(self):
        self.assertFalse(analyze(BAD, ROOT)["ok"])

    def test_deterministic(self):
        self.assertEqual(analyze(GOOD, ROOT), analyze(GOOD, ROOT))

    def test_cli_positive_negative(self):
        for name, code in [("clean", 0), ("flagged", 1)]:
            with self.subTest(name=name):
                p = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "tracehorizonlab",
                        str(ROOT / (name + ".json")),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p.returncode, code, p.stderr)
                self.assertEqual(json.loads(p.stdout), analyze(GOOD if code == 0 else BAD, ROOT))

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text('{"x":1,"x":2}', encoding="utf-8")
            r = subprocess.run(
                [sys.executable, "-m", "tracehorizonlab", str(p), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 2)
            self.assertIn("duplicate JSON key", r.stderr)

    def test_path(self):
        self.assertEqual(
            analyze(GOOD, ROOT)["details"]["critical_path"], ["plan", "search", "answer"]
        )

    def test_parallel_bound(self):
        self.assertEqual(analyze(GOOD, ROOT)["summary"]["critical_seconds"], 9)

    def test_cycle(self):
        with self.assertRaises(ValueError):
            analyze({"tasks": [{"id": "a", "start": 0, "end": 1, "deps": ["a"]}]}, ROOT)

    def test_random_dag_against_path_enumeration(self):
        import random
        from functools import lru_cache

        rng = random.Random(31)
        for _ in range(30):
            tasks = []
            for i in range(7):
                deps = [str(j) for j in range(i) if rng.random() < 0.35]
                tasks.append({"id": str(i), "start": 0, "end": rng.randint(0, 9), "deps": deps})

            @lru_cache(None)
            def lengths(i, tasks=tasks):
                t = tasks[i]
                if not t["deps"]:
                    return [t["end"]]
                return [t["end"] + v for d in t["deps"] for v in lengths(int(d))]

            expected = max(v for i in range(7) for v in lengths(i))
            self.assertEqual(
                analyze({"tasks": tasks}, ROOT)["summary"]["critical_seconds"], expected
            )
