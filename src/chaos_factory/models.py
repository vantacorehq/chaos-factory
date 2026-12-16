"""Typed domain models for experiment scenarios and reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

FaultKind = Literal["latency", "request_loss", "capacity"]


@dataclass(frozen=True, slots=True)
class ServiceConfig:
    capacity_per_second: int
    base_latency_ms: float


@dataclass(frozen=True, slots=True)
class Fault:
    kind: FaultKind
    start_second: int
    end_second: int
    value: float


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    duration_seconds: int
    request_rate_per_second: int
    service: ServiceConfig
    faults: tuple[Fault, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class SecondSample:
    second: int
    offered: int
    accepted: int
    dropped: int
    latency_ms: float


@dataclass(frozen=True, slots=True)
class ExperimentReport:
    schema_version: int
    scenario: dict[str, Any]
    seed: int
    started_at: str
    finished_at: str
    total_offered: int
    total_accepted: int
    total_dropped: int
    availability: float
    mean_latency_ms: float
    p95_latency_ms: float
    resilience_score: float
    samples: tuple[dict[str, int | float], ...]
    events: tuple[dict[str, int | float | str], ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
