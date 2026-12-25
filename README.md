# TraceHorizonLab

**Find the dependency chain that limits trace latency.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

Elapsed time can hide serialized tool dependencies. Compute a DAG critical path (longest sum of task durations) and compare it with actual span and ordering.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
tracehorizonlab examples/clean.json
tracehorizonlab examples/flagged.json --json
```

Or run without installing: `python tracehorizonlab.py examples/clean.json`.

## Input contract

tasks: unique id, start, end in seconds, and deps containing predecessor IDs. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from tracehorizonlab import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
tasks: 4
critical_seconds: 9.0
observed_seconds: 9.0
ordering_errors: 0
exit: 0
```
### Flagged fixture

```text
tasks: 2
critical_seconds: 8.0
observed_seconds: 6.0
ordering_errors: 1
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Related projects

[CRISP](https://github.com/uber-research/CRISP) and [Agency](https://github.com/agency-project/agency) perform broader trace analysis. This tool only needs a small explicit JSON DAG and reports dependency-order violations as well as a duration lower bound.

## Limits

A duration-only critical path is a lower bound if scheduling and contention change. It is not an automatic rescheduler.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.
