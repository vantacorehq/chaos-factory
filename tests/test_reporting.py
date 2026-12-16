import json

import pytest

from chaos_factory.engine import run_experiment
from chaos_factory.reporting import format_summary, load_report, save_report
from chaos_factory.scenario import parse_scenario

DATA = {
    "name": "report-check",
    "duration_seconds": 2,
    "request_rate_per_second": 5,
    "service": {"capacity_per_second": 5, "base_latency_ms": 10},
    "faults": [],
}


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
