"""Deterministic in-process service simulation."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from typing import Any

from chaos_factory.models import ExperimentReport, Scenario, SecondSample


def _weighted_percentile(values: list[tuple[float, int]], percentile: float) -> float:
    """Return a nearest-rank percentile without expanding repeated request latencies."""
    total = sum(weight for _, weight in values)
    if total == 0:
        return 0.0
    rank = max(1, min(total, int(total * percentile + 0.999999)))
    cumulative = 0
    for value, weight in sorted(values):
        cumulative += weight
        if cumulative >= rank:
            return round(value, 3)
    raise RuntimeError("weighted percentile rank was not reached")


def run_experiment(scenario: Scenario, seed: int) -> ExperimentReport:
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")

    rng = random.Random(seed)
    started = datetime.now(UTC).isoformat()
    samples: list[SecondSample] = []
    weighted_latencies: list[tuple[float, int]] = []
    events: list[dict[str, int | float | str]] = []

    for second in range(scenario.duration_seconds):
        active = [f for f in scenario.faults if f.start_second <= second < f.end_second]
        loss_rate = min(sum(f.value for f in active if f.kind == "request_loss"), 1.0)
        latency_add = sum(f.value for f in active if f.kind == "latency")
        capacity_factor = 1.0
        for fault in active:
            if fault.kind == "capacity":
                capacity_factor *= fault.value

        offered = scenario.request_rate_per_second
        capacity = max(1, int(scenario.service.capacity_per_second * capacity_factor))
        randomly_lost = sum(1 for _ in range(offered) if rng.random() < loss_rate)
        eligible = offered - randomly_lost
        accepted = min(eligible, capacity)
        dropped = offered - accepted
        congestion = max(0, eligible - capacity)
        latency = scenario.service.base_latency_ms + latency_add
        if accepted:
            latency += congestion / accepted * scenario.service.base_latency_ms
            weighted_latencies.append((round(latency, 3), accepted))
        latency = round(latency, 3)

        samples.append(SecondSample(second, offered, accepted, dropped, latency))
        if active:
            for fault in active:
                events.append({"second": second, "kind": fault.kind, "value": fault.value})

    total_offered = sum(sample.offered for sample in samples)
    total_accepted = sum(sample.accepted for sample in samples)
    total_dropped = total_offered - total_accepted
    availability = total_accepted / total_offered if total_offered else 1.0
    mean_latency = (
        sum(value * weight for value, weight in weighted_latencies) / total_accepted
        if total_accepted else 0.0
    )
    p95 = _weighted_percentile(weighted_latencies, 0.95)
    reported_mean_latency = round(mean_latency, 3)
    latency_factor = min(
        1.0, scenario.service.base_latency_ms / max(reported_mean_latency, 0.1)
    )
    score = round(max(0.0, min(100.0, availability * 80 + latency_factor * 20)), 2)

    return ExperimentReport(
        schema_version=1,
        scenario=scenario.to_dict(),
        seed=seed,
        started_at=started,
        finished_at=datetime.now(UTC).isoformat(),
        total_offered=total_offered,
        total_accepted=total_accepted,
        total_dropped=total_dropped,
        availability=round(availability, 6),
        mean_latency_ms=reported_mean_latency,
        p95_latency_ms=p95,
        resilience_score=score,
        samples=tuple({
            "second": sample.second,
            "offered": sample.offered,
            "accepted": sample.accepted,
            "dropped": sample.dropped,
            "latency_ms": sample.latency_ms,
        } for sample in samples),
        events=tuple(events),
    )


def replay_data(report: dict[str, Any]) -> tuple[Scenario, int]:
    from chaos_factory.scenario import parse_scenario

    if not isinstance(report, dict) or report.get("schema_version") != 1:
        raise ValueError("unsupported report schema_version")
    seed = report.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("report seed must be a signed 64-bit integer")
    return parse_scenario(report.get("scenario")), seed
