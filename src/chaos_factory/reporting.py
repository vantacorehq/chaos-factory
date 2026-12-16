"""Report persistence and human-readable summaries."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from chaos_factory.models import ExperimentReport


def save_report(report: ExperimentReport, path: str | Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n"
    destination.write_text(payload, encoding="utf-8")


def load_report(path: str | Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read report: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid report JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("report root must be an object")
    return data


def format_summary(report: dict[str, Any]) -> str:
    required = {
        "scenario", "seed", "total_offered", "total_accepted", "total_dropped",
        "availability", "mean_latency_ms", "p95_latency_ms", "resilience_score",
    }
    missing = required - report.keys()
    if missing:
        raise ValueError(f"report is missing fields: {sorted(missing)}")
    scenario = report["scenario"]
    name = scenario.get("name", "<unnamed>") if isinstance(scenario, dict) else "<invalid>"
    return "\n".join([
        f"Experiment: {name}",
        f"Seed: {report['seed']}",
        f"Requests: {report['total_accepted']}/{report['total_offered']} accepted",
        f"Dropped: {report['total_dropped']}",
        f"Availability: {report['availability']:.2%}",
        f"Mean latency: {report['mean_latency_ms']:.2f} ms",
        f"P95 latency: {report['p95_latency_ms']:.2f} ms",
        f"Resilience score: {report['resilience_score']:.2f}/100",
    ])
