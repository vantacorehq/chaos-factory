"""Deterministic multi-seed experiment sweeps and distribution summaries."""

from __future__ import annotations

import math
from typing import Any

from chaos_factory.engine import run_experiment
from chaos_factory.models import Scenario

_MAX_RUNS = 1_000
_METRICS = (
    "availability",
    "mean_latency_ms",
    "p95_latency_ms",
    "resilience_score",
    "total_dropped",
)


def _quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("cannot calculate statistics for an empty sample")
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return round(ordered[lower], 6)
    fraction = position - lower
    return round(ordered[lower] * (1 - fraction) + ordered[upper] * fraction, 6)


def run_sweep(scenario: Scenario, seed: int, runs: int) -> dict[str, Any]:
    """Run a reproducible seed range and summarize metric distributions."""
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")
    if isinstance(runs, bool) or not isinstance(runs, int) or not 1 <= runs <= _MAX_RUNS:
        raise ValueError(f"runs must be an integer between 1 and {_MAX_RUNS}")
    if seed + runs - 1 >= 2**63:
        raise ValueError("seed range exceeds the signed 64-bit integer limit")
    total_requests = scenario.duration_seconds * scenario.request_rate_per_second * runs
    if total_requests > 20_000_000:
        raise ValueError("sweep exceeds the 20000000-request execution envelope")

    values: dict[str, list[float]] = {metric: [] for metric in _METRICS}
    for offset in range(runs):
        report = run_experiment(scenario, seed + offset)
        for metric in _METRICS:
            values[metric].append(float(getattr(report, metric)))

    distributions: dict[str, dict[str, float]] = {}
    for metric, samples in values.items():
        mean = math.fsum(samples) / runs
        variance = math.fsum((value - mean) ** 2 for value in samples) / runs
        distributions[metric] = {
            "min": round(min(samples), 6),
            "mean": round(mean, 6),
            "median": _quantile(samples, 0.5),
            "p95": _quantile(samples, 0.95),
            "p99": _quantile(samples, 0.99),
            "max": round(max(samples), 6),
            "population_stddev": round(math.sqrt(variance), 6),
        }

    return {
        "schema_version": 1,
        "scenario": scenario.to_dict(),
        "seed_start": seed,
        "seed_end": seed + runs - 1,
        "runs": runs,
        "metrics": distributions,
    }
