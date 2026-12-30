import pytest

from chaos_factory.scenario import parse_scenario
from chaos_factory.sweep import run_sweep

SCENARIO = {
    "name": "sweep-check",
    "duration_seconds": 4,
    "request_rate_per_second": 12,
    "service": {"capacity_per_second": 10, "base_latency_ms": 20},
    "faults": [{"kind": "request_loss", "start_second": 1, "end_second": 3, "value": 0.2}],
}


def test_sweep_is_reproducible_and_reports_distribution_statistics() -> None:
    scenario = parse_scenario(SCENARIO)
    first = run_sweep(scenario, 100, 12)
    second = run_sweep(scenario, 100, 12)
    assert first == second
    assert first["runs"] == 12
    assert first["seed_start"] == 100
    assert first["seed_end"] == 111
    assert set(first["metrics"]["availability"]) == {
        "min",
        "mean",
        "median",
        "p95",
        "p99",
        "max",
        "population_stddev",
    }


def test_sweep_is_sensitive_to_seed_range() -> None:
    scenario = parse_scenario(SCENARIO)
    first = run_sweep(scenario, 100, 12)
    second = run_sweep(scenario, 101, 12)
    assert first["seed_start"] != second["seed_start"]


@pytest.mark.parametrize(
    ("seed", "runs", "message"),
    [
        (True, 1, "seed"),
        (2**63, 1, "seed"),
        (2**63 - 1, 2, "seed range"),
        (1, 0, "runs"),
        (1, 1001, "runs"),
        (1, True, "runs"),
    ],
)
def test_sweep_rejects_invalid_bounds(seed, runs, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        run_sweep(parse_scenario(SCENARIO), seed, runs)


def test_sweep_enforces_execution_envelope() -> None:
    large = parse_scenario(
        {
            "name": "execution-envelope-check",
            "duration_seconds": 3600,
            "request_rate_per_second": 100,
            "service": {"capacity_per_second": 100, "base_latency_ms": 5},
            "faults": [],
        }
    )
    with pytest.raises(ValueError, match="execution envelope"):
        run_sweep(large, 1, 100)
