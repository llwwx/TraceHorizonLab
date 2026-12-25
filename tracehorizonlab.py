"""Local-first project analysis and CLI."""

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


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "TraceHorizonLab"
TAGLINE = "Find the dependency chain that limits trace latency."


def analyze(data, base_dir):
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
    chains = {}
    pending = set(tasks)
    violations = []
    while pending:
        eligible = sorted(k for k in pending if all(d in done for d in tasks[k][2]))
        if not eligible:
            raise ValueError("cycle in dependency graph")
        for k in eligible:
            a, b, ds = tasks[k]
            prev = max(ds, key=lambda d: (done[d], d)) if ds else None
            done[k] = b - a + (done[prev] if prev is not None else 0)
            chains[k] = (chains[prev] if prev is not None else []) + [k]
            for d in ds:
                if tasks[d][1] > a:
                    violations.append({"dependent": k, "predecessor": d})
            pending.remove(k)
    end = max(done, key=lambda k: (done[k], k))
    span = max(b for _, b, _ in tasks.values()) - min(a for a, _, _ in tasks.values())
    return report(
        not violations,
        {
            "tasks": len(tasks),
            "critical_seconds": done[end],
            "observed_seconds": span,
            "ordering_errors": len(violations),
        },
        {"critical_path": chains[end], "violations": violations},
    )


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
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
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
