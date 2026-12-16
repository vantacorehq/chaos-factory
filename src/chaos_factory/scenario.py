"""Strict scenario parsing and validation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, cast

from chaos_factory.models import Fault, FaultKind, Scenario, ServiceConfig

_ALLOWED_FAULTS = {"latency", "request_loss", "capacity"}


class ScenarioError(ValueError):
    """Raised when a scenario is malformed or unsafe."""


def _integer(value: Any, field: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ScenarioError(f"{field} must be an integer >= {minimum}")
    return value


def _number(value: Any, field: str, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioError(f"{field} must be a number")
    result = float(value)
    if not math.isfinite(result) or result < minimum or (maximum is not None and result > maximum):
        limit = f" and <= {maximum}" if maximum is not None else ""
        raise ScenarioError(f"{field} must be finite, >= {minimum}{limit}")
    return result


def parse_scenario(data: Any) -> Scenario:
    if not isinstance(data, dict):
        raise ScenarioError("scenario root must be a JSON object")
    required = {"name", "duration_seconds", "request_rate_per_second", "service", "faults"}
    missing = required - data.keys()
    extra = data.keys() - required
    if missing or extra:
        raise ScenarioError(
            f"scenario keys mismatch; missing={sorted(missing)}, extra={sorted(extra)}"
        )

    name = data["name"]
    if not isinstance(name, str) or not name.strip() or len(name) > 80:
        raise ScenarioError("name must be a non-empty string of at most 80 characters")
    duration = _integer(data["duration_seconds"], "duration_seconds", 1)
    if duration > 3600:
        raise ScenarioError("duration_seconds must be <= 3600")
    rate = _integer(data["request_rate_per_second"], "request_rate_per_second", 1)
    if rate > 100_000:
        raise ScenarioError("request_rate_per_second must be <= 100000")
    if duration * rate > 10_000_000:
        raise ScenarioError("duration_seconds * request_rate_per_second must be <= 10000000")

    service_data = data["service"]
    if not isinstance(service_data, dict) or set(service_data) != {
        "capacity_per_second",
        "base_latency_ms",
    }:
        raise ScenarioError("service must contain capacity_per_second and base_latency_ms")
    service = ServiceConfig(
        capacity_per_second=_integer(service_data["capacity_per_second"], "capacity_per_second", 1),
        base_latency_ms=_number(service_data["base_latency_ms"], "base_latency_ms", 0.1, 60_000),
    )

    raw_faults = data["faults"]
    if not isinstance(raw_faults, list) or len(raw_faults) > 100:
        raise ScenarioError("faults must be a list containing at most 100 entries")
    faults: list[Fault] = []
    for index, item in enumerate(raw_faults):
        label = f"faults[{index}]"
        if not isinstance(item, dict) or set(item) != {
            "kind",
            "start_second",
            "end_second",
            "value",
        }:
            raise ScenarioError(f"{label} must contain kind, start_second, end_second, value")
        kind = item["kind"]
        if not isinstance(kind, str) or kind not in _ALLOWED_FAULTS:
            raise ScenarioError(f"{label}.kind must be one of {sorted(_ALLOWED_FAULTS)}")
        start = _integer(item["start_second"], f"{label}.start_second", 0)
        end = _integer(item["end_second"], f"{label}.end_second", 1)
        if start >= end or end > duration:
            raise ScenarioError(f"{label} interval must satisfy 0 <= start < end <= duration")
        if kind == "request_loss":
            value = _number(item["value"], f"{label}.value", 0, 1)
        elif kind == "latency":
            value = _number(item["value"], f"{label}.value", 0, 60_000)
        else:
            value = _number(item["value"], f"{label}.value", 0.01, 1)
        faults.append(Fault(cast(FaultKind, kind), start, end, value))

    return Scenario(name.strip(), duration, rate, service, tuple(faults))


def load_scenario(path: str | Path) -> Scenario:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ScenarioError(f"cannot read scenario: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"invalid JSON at line {exc.lineno}, column {exc.colno}") from exc
    return parse_scenario(data)
