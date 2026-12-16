from chaos_factory.engine import run_experiment
from chaos_factory.scenario import parse_scenario

BASE = {
    "name": "determinism",
    "duration_seconds": 8,
    "request_rate_per_second": 20,
    "service": {"capacity_per_second": 18, "base_latency_ms": 25},
    "faults": [{
        "kind": "request_loss", "start_second": 2, "end_second": 6, "value": 0.2
    }],
}


def test_same_seed_reproduces_metrics_and_events() -> None:
    scenario = parse_scenario(BASE)
    first = run_experiment(scenario, 123)
    second = run_experiment(scenario, 123)
    assert first.samples == second.samples
    assert first.events == second.events
    assert first.resilience_score == second.resilience_score


def test_different_seed_can_change_random_fault_outcomes() -> None:
    scenario = parse_scenario(BASE)
    first = run_experiment(scenario, 123)
    second = run_experiment(scenario, 456)
    assert first.total_dropped != second.total_dropped


def test_baseline_is_fully_available() -> None:
    scenario = parse_scenario({**BASE, "faults": [], "request_rate_per_second": 10})
    report = run_experiment(scenario, 42)
    assert report.availability == 1.0
    assert report.total_dropped == 0


def test_seed_validation() -> None:
    scenario = parse_scenario(BASE)
    try:
        run_experiment(scenario, True)
    except ValueError as exc:
        assert "seed" in str(exc)
    else:
        raise AssertionError("boolean seed must be rejected")


def test_weighted_latency_percentile_avoids_request_expansion() -> None:
    from chaos_factory.engine import _weighted_percentile

    assert _weighted_percentile([(10.0, 95), (100.0, 5)], 0.95) == 10.0
    assert _weighted_percentile([(10.0, 95), (100.0, 5)], 0.96) == 100.0
