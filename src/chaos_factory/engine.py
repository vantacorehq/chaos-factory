"""Deterministic in-process service simulation."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from statistics import fmean
from typing import Any

from chaos_factory.models import ExperimentReport, Scenario, SecondSample


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * percentile + 0.5)))
    return round(ordered[index], 3)


def run_experiment(scenario: Scenario, seed: int) -> ExperimentReport:
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")

    rng = random.Random(seed)
    started = datetime.now(UTC).isoformat()
    samples: list[SecondSample] = []
    latencies: list[float] = []
    events: list[dict[str, int | float | str]] = []

    for second in range(scenario.duration_seconds):
        active = [f for f in scenario.faults if f.start_second <= second < f.end_second]
        loss_rate = sum(f.value for f in active if f.kind == "request_loss")
        loss_rate = min(loss_rate, 1.0)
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
        latency = round(latency, 3)

        sample = SecondSample(second, offered, accepted, dropped, latency)
        samples.append(sample)
        if accepted:
            latencies.extend([latency] * accepted)
        if active:
            for fault in active:
                events.append({
                    "second": second, "kind": fault.kind, "value": fault.value
                })

    total_offered = sum(s.offered for s in samples)
    total_accepted = sum(s.accepted for s in samples)
    total_dropped = total_offered - total_accepted
    availability = total_accepted / total_offered if total_offered else 1.0
    mean_latency = fmean(latencies) if latencies else 0.0
    p95 = _percentile(latencies, 0.95)
    latency_factor = min(1.0, scenario.service.base_latency_ms / max(mean_latency, 0.1))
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
        mean_latency_ms=round(mean_latency, 3),
        p95_latency_ms=p95,
        resilience_score=score,
        samples=tuple({
            "second": s.second, "offered": s.offered, "accepted": s.accepted,
            "dropped": s.dropped, "latency_ms": s.latency_ms
        } for s in samples),
        events=tuple(events),
    )


def replay_data(report: dict[str, Any]) -> tuple[Scenario, int]:
    from chaos_factory.scenario import parse_scenario

    if report.get("schema_version") != 1:
        raise ValueError("unsupported report schema_version")
    return parse_scenario(report.get("scenario")), int(report["seed"])
