"""Report persistence, integrity validation, and human-readable summaries."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

from chaos_factory.engine import run_experiment
from chaos_factory.models import ExperimentReport
from chaos_factory.scenario import parse_scenario


def save_report(report: ExperimentReport, path: str | Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n"
    destination.write_text(payload, encoding="utf-8")


def validate_report(report: Any) -> dict[str, Any]:
    """Validate the complete v1 report and its cross-field invariants."""
    if not isinstance(report, dict):
        raise ValueError("report root must be an object")

    required = {
        "schema_version", "scenario", "seed", "started_at", "finished_at",
        "total_offered", "total_accepted", "total_dropped", "availability",
        "mean_latency_ms", "p95_latency_ms", "resilience_score", "samples", "events",
    }
    missing = required - report.keys()
    if missing:
        raise ValueError(f"report is missing fields: {sorted(missing)}")
    if isinstance(report["schema_version"], bool) or report["schema_version"] != 1:
        raise ValueError("unsupported report schema_version")

    scenario_data = report["scenario"]
    if isinstance(scenario_data, dict) and isinstance(scenario_data.get("faults"), tuple):
        scenario_data = {**scenario_data, "faults": list(scenario_data["faults"])}
    scenario = parse_scenario(scenario_data)
    seed = report["seed"]
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("report seed must be a signed 64-bit integer")
    for field in ("started_at", "finished_at"):
        if not isinstance(report[field], str) or not report[field]:
            raise ValueError(f"report {field} must be a non-empty timestamp string")

    # Verify measurements against the deterministic scenario and seed.
    replay = run_experiment(scenario, seed).to_dict()
    replay_fields = (
        "total_offered", "total_accepted", "total_dropped", "availability",
        "mean_latency_ms", "p95_latency_ms", "resilience_score", "samples", "events",
    )
    for field in replay_fields:
        if report[field] != replay[field]:
            raise ValueError(f"report {field} does not match deterministic replay")

    def integer(field: str) -> int:
        value = report[field]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"report {field} must be a non-negative integer")
        return value

    def number(field: str, minimum: float = 0.0, maximum: float | None = None) -> float:
        value = report[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"report {field} must be numeric")
        result = float(value)
        if (
            not math.isfinite(result)
            or result < minimum
            or (maximum is not None and result > maximum)
        ):
            raise ValueError(f"report {field} is outside supported bounds")
        return result

    offered = integer("total_offered")
    accepted = integer("total_accepted")
    dropped = integer("total_dropped")
    if accepted > offered or dropped != offered - accepted:
        raise ValueError("report request totals are inconsistent")

    availability = number("availability", 0.0, 1.0)
    mean_latency = number("mean_latency_ms")
    p95_latency = number("p95_latency_ms")
    resilience_score = number("resilience_score", 0.0, 100.0)

    samples = report["samples"]
    if not isinstance(samples, (list, tuple)) or len(samples) != scenario.duration_seconds:
        raise ValueError("report samples must contain one entry per scenario second")

    sample_totals = {"offered": 0, "accepted": 0, "dropped": 0}
    weighted_latency: list[tuple[float, int]] = []
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or set(sample) != {
            "second", "offered", "accepted", "dropped", "latency_ms"
        }:
            raise ValueError(f"sample {index} has an invalid shape")
        if sample["second"] != index or isinstance(sample["second"], bool):
            raise ValueError(f"sample {index} has an invalid or out-of-order second")
        for field in sample_totals:
            value = sample[field]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"sample {index} {field} must be a non-negative integer")
            sample_totals[field] += value
        if (
            sample["accepted"] > sample["offered"]
            or sample["dropped"] != sample["offered"] - sample["accepted"]
        ):
            raise ValueError(f"sample {index} violates request-count invariants")
        latency = sample["latency_ms"]
        if (
            isinstance(latency, bool)
            or not isinstance(latency, (int, float))
            or not math.isfinite(latency)
            or latency < 0
        ):
            raise ValueError(f"sample {index} latency_ms is invalid")
        if sample["accepted"]:
            weighted_latency.append((float(latency), sample["accepted"]))

    if sample_totals != {"offered": offered, "accepted": accepted, "dropped": dropped}:
        raise ValueError("per-second samples do not match report totals")
    calculated_availability = accepted / offered if offered else 1.0
    if not math.isclose(availability, calculated_availability, rel_tol=0.0, abs_tol=1e-5):
        raise ValueError("report availability does not match request totals")

    calculated_mean = (
        sum(value * weight for value, weight in weighted_latency) / accepted if accepted else 0.0
    )
    if not math.isclose(mean_latency, calculated_mean, rel_tol=0.0, abs_tol=0.002):
        raise ValueError("report mean latency does not match per-second samples")
    latency_factor = min(1.0, scenario.service.base_latency_ms / max(mean_latency, 0.1))
    calculated_score = round(max(0.0, min(100.0, availability * 80 + latency_factor * 20)), 2)
    if not math.isclose(resilience_score, calculated_score, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError("report resilience score does not match availability and latency")

    rank = max(1, math.ceil(accepted * 0.95)) if accepted else 0
    cumulative = 0
    calculated_p95 = 0.0
    for value, weight in sorted(weighted_latency):
        cumulative += weight
        if cumulative >= rank:
            calculated_p95 = round(value, 3)
            break
    if not math.isclose(p95_latency, calculated_p95, rel_tol=0.0, abs_tol=0.002):
        raise ValueError("report p95 latency does not match per-second samples")

    events = report["events"]
    if not isinstance(events, (list, tuple)):
        raise ValueError("report events must be an array")
    expected_events = Counter(
        (second, fault.kind, fault.value)
        for second in range(scenario.duration_seconds)
        for fault in scenario.faults
        if fault.start_second <= second < fault.end_second
    )
    actual_events: Counter[tuple[int, str, float]] = Counter()
    for index, event in enumerate(events):
        if not isinstance(event, dict) or set(event) != {"second", "kind", "value"}:
            raise ValueError(f"event {index} has an invalid shape")
        second, kind, value = event["second"], event["kind"], event["value"]
        if isinstance(second, bool) or not isinstance(second, int) or not isinstance(kind, str):
            raise ValueError(f"event {index} has invalid fields")
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"event {index} has an invalid value")
        actual_events[(second, kind, float(value))] += 1
    if actual_events != expected_events:
        raise ValueError("report fault events do not match the scenario definition")

    return report


def load_report(path: str | Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read report: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid report JSON: {exc}") from exc
    return validate_report(data)


def format_summary(report: dict[str, Any]) -> str:
    validate_report(report)
    scenario = report["scenario"]
    return "\n".join([
        f"Experiment: {scenario['name']}",
        f"Seed: {report['seed']}",
        f"Requests: {report['total_accepted']}/{report['total_offered']} accepted",
        f"Dropped: {report['total_dropped']}",
        f"Availability: {report['availability']:.2%}",
        f"Mean latency: {report['mean_latency_ms']:.2f} ms",
        f"P95 latency: {report['p95_latency_ms']:.2f} ms",
        f"Resilience score: {report['resilience_score']:.2f}/100",
    ])
