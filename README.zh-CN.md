<div align="center">

<img src="assets/banner.zh-CN.svg" alt="TraceHorizonLab · 哪项任务有四秒余量？" width="100%">

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/TraceHorizonLab/actions/workflows/ci.yml)

</div>

**找出追踪记录中的关键依赖路径，核对执行顺序，计算并行任务不影响完工时间的可用余量。**

[快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

## 一分钟试跑

检索耗时 5 秒，缓存查询耗时 1 秒，两者从同一计划出发并汇入同一回答。按依赖关系计算，缓存查询仍可多用 4 秒而不延后回答。

在仓库根目录用 Python 3.11 或更高版本运行

```bash
python tracehorizonlab.py examples/slack.json --json
```

[输入](examples/slack.json) → [完整报告](examples/slack.report.json)，`PASS`，退出码 `0`。

<details>
<summary>查看 JSON 示例</summary>

报告中的 `summary`

```json
{"tasks":4,"critical_seconds":9.0,"observed_seconds":9.0,"ordering_errors":0,"zero_slack_tasks":3}
```

</details>

<img src="assets/concept.zh-CN.svg" alt="规划、搜索和回答共占 9 秒。缓存查询在第 3 秒完成，推迟到第 7 秒也不会延长关键路径。" width="100%">

> 优先优化余量为零的任务。图中的余量按依赖模型计算，未纳入工作线程或资源争用。

## 怎样阅读总时差

设置 `task_slack: true` 后查看 `details.task_slack`。正向遍历从统一时间零点计算每项任务的最早完成时刻，反向遍历求该任务之后的最长剩余时长。关键路径总时长减去这两项之和即为总时差。相对误差在 `1e-12` 以内视为并列。

示例中 `plan`、`search`、`answer` 的时差均为零。若两条并行分支耗时相同，二者都能标记为关键任务，`critical_path` 仍保留一条代表路径。该模型未计入实际调度延迟、有限并发和资源争用，记录中的依赖顺序问题仍需单独检查。

## 为什么用 TraceHorizonLab

- 子任务早于父任务结束。
- 并行时长被重复累加。
- 实测耗时小于依赖链下界。

## 工作原理

沿有向无环图寻找任务时长总和最大的依赖链。将这条关键路径的时长与实际跨度对照，并标出前置任务未完成就已开始的任务。

## 快速开始

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python tracehorizonlab.py examples/clean.json
python -m pip install .
tracehorizonlab examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
tracehorizonlab examples/flagged.json
```

<img src="assets/demo.zh-CN.svg" alt="TraceHorizonLab 终端实录，clean.json 退出码 0，flagged.json 退出码 1" width="100%">

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "tasks": 4,
  "critical_seconds": 10.0,
  "observed_seconds": 9.0,
  "ordering_errors": 1
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
tracehorizonlab examples/clean.json --json > report.json
```

## 输入与输出

`tasks` 中每个任务都有唯一的 `id`，`start` 和 `end` 以秒为单位。`deps` 列出直接前置任务的 ID。用记录的开始与结束时间检查先后关系，再比较实际跨度与关键路径时长。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `tasks` | 数组 (4) | 数组 (2) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `tasks` | `4` | `2` |
| `critical_seconds` | `9.0` | `8.0` |
| `observed_seconds` | `9.0` | `6.0` |
| `ordering_errors` | `0` | `1` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
tracehorizonlab [-h] [--version] [--json] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

时长下界不包含资源争用和调度变化。

## 相关项目

[CRISP](https://github.com/uber-research/CRISP) 和 [Agency](https://github.com/agency-project/agency) 支持更广泛的执行轨迹分析。TraceHorizonLab 只需用 JSON 明确列出任务及其依赖组成的有向无环图，即可检查依赖顺序并估算总耗时下界。

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，仅用标准库，版本 0.1.0，0BSD" width="490">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)
