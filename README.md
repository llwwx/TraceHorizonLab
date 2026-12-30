<div align="center">

<img src="assets/banner.svg" alt="TraceHorizonLab · Which task can slip four seconds?" width="100%">

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/TraceHorizonLab/actions/workflows/ci.yml)

</div>

**Find a trace’s critical dependency path, check task ordering and see how much each parallel task can slip before the finish moves.**

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

## One-minute demo

Search takes 5 seconds while a cache lookup takes 1. Both follow the same plan and feed the same answer. The cache task can take 4 seconds longer before it delays that answer in the dependency model.

From the checkout with Python 3.11 or later

```bash
python tracehorizonlab.py examples/slack.json --json
```

[Input](examples/slack.json) → [Full report](examples/slack.report.json) · `PASS` · exit `0`.

<details>
<summary>Inspect the JSON example</summary>

Reported `summary`

```json
{"tasks":4,"critical_seconds":9.0,"observed_seconds":9.0,"ordering_errors":0,"zero_slack_tasks":3}
```

</details>

<img src="assets/concept.svg" alt="Plan, search and answer fill 9 seconds. The cache lookup ends at 3 seconds and can slip to 7 without extending the critical path." width="100%">

> Optimize the zero-slack tasks first. These margins follow the dependency model and do not account for worker or resource contention.

## Reading total slack

Set `task_slack: true` to add `details.task_slack`. A forward pass computes each earliest finish from a common time zero. A reverse pass computes the longest remaining duration after that task. Subtract their sum from the critical duration to obtain slack. Durations within a relative tolerance of `1e-12` are treated as tied.

In this trace `plan`, `search` and `answer` have zero slack. If two parallel branches tie, both appear as critical even though `critical_path` shows just one representative chain. Actual scheduling delays, limited workers and resource contention are outside this model. Check ordering errors separately.

## Why TraceHorizonLab?

- A child starts before its parent finishes.
- Parallel work is summed twice.
- An observed trace beats its dependency bound.

## How it works

Elapsed time can hide serialized tool dependencies. Compute a DAG critical path (longest sum of task durations) and compare it with actual span and ordering.

## Quick start

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python tracehorizonlab.py examples/clean.json
python -m pip install .
tracehorizonlab examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
tracehorizonlab examples/flagged.json
```

<img src="assets/demo.svg" alt="TraceHorizonLab terminal runs, clean.json exits 0 and flagged.json exits 1" width="100%">

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from tracehorizonlab import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["tasks"][3]["start"] = 6
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "tasks": 4,
  "critical_seconds": 10.0,
  "observed_seconds": 9.0,
  "ordering_errors": 1
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
tracehorizonlab examples/clean.json --json > report.json
```

## Input and output

tasks: unique id, start, end in seconds, and deps containing predecessor IDs.

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `tasks` | array (4) | array (2) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `tasks` | `4` | `2` |
| `critical_seconds` | `9.0` | `8.0` |
| `observed_seconds` | `9.0` | `6.0` |
| `ordering_errors` | `0` | `1` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
tracehorizonlab [-h] [--version] [--json] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

A duration-only critical path is a lower bound if scheduling and contention change. It is not an automatic rescheduler.

## Related projects

[CRISP](https://github.com/uber-research/CRISP) and [Agency](https://github.com/agency-project/agency) perform broader trace analysis. This tool only needs a small explicit JSON DAG and reports dependency-order violations as well as a duration lower bound.

## Development

<img src="assets/badges.svg" alt="Python 3.11+, standard library, v0.1.0, 0BSD" width="490">

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)
