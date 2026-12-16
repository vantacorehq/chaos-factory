import math

import pytest

from chaos_factory.scenario import ScenarioError, parse_scenario

VALID = {
    "name": "test",
    "duration_seconds": 5,
    "request_rate_per_second": 10,
    "service": {"capacity_per_second": 12, "base_latency_ms": 20},
    "faults": [],
}


def test_parse_valid_scenario() -> None:
    scenario = parse_scenario(VALID)
    assert scenario.name == "test"
    assert scenario.duration_seconds == 5
    assert scenario.faults == ()


@pytest.mark.parametrize(
    "change",
    [
        {"duration_seconds": 0},
        {"duration_seconds": True},
        {"request_rate_per_second": 100001},
        {"unknown": "field"},
    ],
)
def test_reject_invalid_scenario(change: dict[str, object]) -> None:
    with pytest.raises(ScenarioError):
        parse_scenario({**VALID, **change})


def test_reject_fault_outside_duration() -> None:
    data = {
        **VALID,
        "faults": [{"kind": "latency", "start_second": 2, "end_second": 8, "value": 10}],
    }
    with pytest.raises(ScenarioError):
        parse_scenario(data)


def test_reject_loss_rate_above_one() -> None:
    data = {
        **VALID,
        "faults": [{"kind": "request_loss", "start_second": 0, "end_second": 2, "value": 1.1}],
    }
    with pytest.raises(ScenarioError):
        parse_scenario(data)


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_reject_non_finite_latency(value: float) -> None:
    data = {
        **VALID,
        "service": {"capacity_per_second": 12, "base_latency_ms": value},
    }
    with pytest.raises(ScenarioError, match="finite"):
        parse_scenario(data)


def test_reject_non_string_fault_kind() -> None:
    data = {**VALID, "faults": [{"kind": [], "start_second": 0, "end_second": 1, "value": 1}]}
    with pytest.raises(ScenarioError, match="kind"):
        parse_scenario(data)
