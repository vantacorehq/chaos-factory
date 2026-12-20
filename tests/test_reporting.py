import json

import pytest

from chaos_factory.engine import run_experiment
from chaos_factory.reporting import format_summary, load_report, save_report, validate_report
from chaos_factory.scenario import parse_scenario

DATA = {
    "name": "report-check",
    "duration_seconds": 2,
    "request_rate_per_second": 5,
    "service": {"capacity_per_second": 5, "base_latency_ms": 10},
    "faults": [],
}


def make_report() -> dict:
    return run_experiment(parse_scenario(DATA), 7).to_dict()


def test_report_round_trip(tmp_path) -> None:
    report = run_experiment(parse_scenario(DATA), 7)
    path = tmp_path / "nested" / "report.json"
    save_report(report, path)
    loaded = load_report(path)
    assert loaded["seed"] == 7
    assert loaded["total_accepted"] == 10
    assert "Resilience score" in format_summary(loaded)


def test_invalid_json_report_fails(tmp_path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid report JSON"):
        load_report(path)


def test_report_is_valid_json(tmp_path) -> None:
    path = tmp_path / "report.json"
    save_report(run_experiment(parse_scenario(DATA), 1), path)
    assert isinstance(json.loads(path.read_text(encoding="utf-8")), dict)


def test_rejects_totals_that_do_not_match_samples() -> None:
    report = make_report()
    report["total_accepted"] -= 1
    with pytest.raises(ValueError, match="inconsistent|do not match"):
        validate_report(report)


def test_rejects_tampered_fault_events() -> None:
    data = {
        **DATA,
        "faults": [
            {"kind": "latency", "start_second": 0, "end_second": 1, "value": 20}
        ],
    }
    report = run_experiment(parse_scenario(data), 7).to_dict()
    report["events"] = []
    with pytest.raises(ValueError, match="fault events"):
        validate_report(report)


def test_rejects_non_finite_metrics() -> None:
    report = make_report()
    report["mean_latency_ms"] = float("nan")
    with pytest.raises(ValueError, match="outside supported bounds"):
        validate_report(report)


def test_rejects_wrong_sample_duration() -> None:
    report = make_report()
    report["samples"] = list(report["samples"])
    report["samples"].pop()
    with pytest.raises(ValueError, match="one entry per scenario second"):
        validate_report(report)


def test_rejects_tampered_resilience_score() -> None:
    report = make_report()
    report["resilience_score"] = 0.0
    with pytest.raises(ValueError, match="resilience score"):
        validate_report(report)


def test_rejects_samples_that_do_not_match_seeded_replay() -> None:
    scenario = {
        **DATA,
        "service": {"capacity_per_second": 10, "base_latency_ms": 10},
    }
    report = run_experiment(parse_scenario(scenario), 7).to_dict()
    report["samples"] = [
        {**report["samples"][0], "offered": 4, "accepted": 4},
        {**report["samples"][1], "offered": 6, "accepted": 6},
    ]
    assert sum(sample["offered"] for sample in report["samples"]) == report["total_offered"]
    assert sum(sample["accepted"] for sample in report["samples"]) == report["total_accepted"]
    with pytest.raises(ValueError, match="samples.*deterministic replay"):
        validate_report(report)
