"""Regression cases for slack."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import tracehorizonlab as tool

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def load(name="slack"):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf8"))


def check(**changes):
    return tool.analyze({**load(), **changes}, EXAMPLES)


class SlackTest(unittest.TestCase):
    def test_example_and_cli(self):
        payload = load()
        expected = load("slack.report")
        self.assertEqual(tool.analyze(payload, EXAMPLES), expected)
        self.assertEqual(payload, load())
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(tool.main([str(EXAMPLES / "slack.json"), "--json"]), 0)
        self.assertEqual(json.loads(output.getvalue()), expected)

    def test_unrepresentable_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for invalid in ("1e999", "[" * 10000 + "0" + "]" * 10000):
                path.write_text(
                    json.dumps(load())[:-1] + ', "extra":' + invalid + "}", encoding="utf8"
                )
                stderr, stdout = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(tool.main([str(path), "--json"]), 2)
                self.assertFalse(stdout.getvalue())
                self.assertIn("input error:", stderr.getvalue())

    def test_slack_is_downstream_sensitive(self):
        result = check()
        values = {r["id"]: r["slack_seconds"] for r in result["details"]["task_slack"]}
        self.assertEqual(values, {"plan": 0, "search": 0, "cache": 4, "answer": 0})
        self.assertEqual(result, check(tasks=load()["tasks"][::-1]))

    def test_parallel_tie(self):
        tasks = load()["tasks"]
        tasks[2]["end"] = 7
        result = check(tasks=tasks)
        self.assertEqual(result["summary"]["zero_slack_tasks"], 4)
        self.assertEqual(result["details"]["critical_path"], ["plan", "search", "answer"])

    def test_long_chain(self):
        tasks = [
            dict(id=str(k), start=k, end=k + 1, deps=[str(k - 1)] if k else []) for k in range(3000)
        ]
        result = check(tasks=tasks[::-1])
        self.assertEqual(result["summary"]["critical_seconds"], 3000)
        self.assertEqual(result["summary"]["zero_slack_tasks"], 3000)

    def test_independent_task_and_bad_switch(self):
        result = check(tasks=load()["tasks"] + [dict(id="X", start=11, end=13)])
        self.assertEqual(result["details"]["task_slack"][0]["slack_seconds"], 7)
        with self.assertRaises(ValueError):
            check(task_slack=1)
