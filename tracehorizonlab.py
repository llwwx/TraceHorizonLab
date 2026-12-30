"""Find the dependency chain that limits trace latency."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"number out of range: {value}")
    return parsed


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "TraceHorizonLab"
TAGLINE = "Find the dependency chain that limits trace latency."


def _slack(tasks, finish, horizon):
    """Reverse the topological pass to compute longest downstream duration."""
    tail = dict.fromkeys(tasks, 0.0)
    for key in reversed(finish):
        start, end, deps = tasks[key]
        suffix = (end - start) + tail[key]
        for parent in deps:
            tail[parent] = max(tail[parent], suffix)
    result = []
    for key in sorted(tasks):
        through = finish[key] + tail[key]
        slack = 0.0 if math.isclose(through, horizon, rel_tol=1e-12) else max(0, horizon - through)
        result.append({"id": key, "earliest_finish": finish[key], "slack_seconds": slack})
    return result


def analyze(data, base_dir):
    from graphlib import CycleError, TopologicalSorter

    include_slack = data.get("task_slack", False)
    if not isinstance(include_slack, bool):
        raise ValueError("task_slack must be boolean")
    tasks = {}
    for x in rows(data, "tasks"):
        k = x["id"]
        a = num(x["start"])
        b = num(x["end"])
        ds = x.get("deps", [])
        if (
            not isinstance(k, str)
            or not k
            or k in tasks
            or b < a
            or a < 0
            or not isinstance(ds, list)
            or any(not isinstance(d, str) for d in ds)
            or len(set(ds)) != len(ds)
        ):
            raise ValueError("invalid or duplicate task")
        tasks[k] = (a, b, ds)
    if not tasks:
        raise ValueError("need tasks")
    if any(d not in tasks for _, _, ds in tasks.values() for d in ds):
        raise ValueError("unknown dependency")
    done = {}
    predecessor = {}
    graph = TopologicalSorter({k: deps for k, (_, _, deps) in tasks.items()})
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError("cycle in dependency graph") from exc
    violations = []
    while graph.is_active():
        ready = sorted(graph.get_ready())
        for k in ready:
            a, b, ds = tasks[k]
            prev = max(ds, key=lambda d: (done[d], d)) if ds else None
            done[k] = b - a + (done[prev] if prev is not None else 0)
            if not math.isfinite(done[k]):
                raise ValueError("dependency duration exceeds float range")
            predecessor[k] = prev
            for d in ds:
                if tasks[d][1] > a:
                    violations.append({"dependent": k, "predecessor": d})
        graph.done(*ready)
    end = max(done, key=lambda k: (done[k], k))
    span = max(b for _, b, _ in tasks.values()) - min(a for a, _, _ in tasks.values())
    path = []
    cursor = end
    while cursor is not None:
        path.append(cursor)
        cursor = predecessor[cursor]
    result = report(
        not violations,
        {
            "tasks": len(tasks),
            "critical_seconds": done[end],
            "observed_seconds": span,
            "ordering_errors": len(violations),
        },
        {"critical_path": path[::-1], "violations": violations},
    )
    if include_slack:
        table = _slack(tasks, done, done[end])
        result["details"]["task_slack"] = table
        result["summary"]["zero_slack_tasks"] = sum(row["slack_seconds"] == 0 for row in table)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
            parse_float=_finite_float,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
