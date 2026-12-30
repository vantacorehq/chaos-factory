from __future__ import annotations

import json
import time
from pathlib import Path

from chaos_factory.scenario import parse_scenario
from chaos_factory.sweep import run_sweep

ROUNDS = 21
SEEDS = 10


def percentile(values: list[int], percent: int) -> int:
    ordered = sorted(values)
    return ordered[((len(ordered) - 1) * percent + 99) // 100]


def main() -> None:
    source = Path("examples/degraded-checkout.json")
    scenario = parse_scenario(json.loads(source.read_text(encoding="utf-8")))
    samples = []
    for _ in range(ROUNDS):
        started = time.perf_counter_ns()
        report = run_sweep(scenario, 42, SEEDS)
        samples.append(time.perf_counter_ns() - started)
        if report["runs"] != SEEDS:
            raise RuntimeError("sweep did not execute all deterministic seeds")
        for metric in report["metrics"].values():
            if "p99" not in metric:
                raise RuntimeError("sweep report omitted p99 distribution")
    p50 = percentile(samples, 50)
    p99 = percentile(samples, 99)
    print(
        f"chaos-factory-sweep: seeds={SEEDS} rounds={ROUNDS} "
        f"throughput_p50={SEEDS * 1e9 / p50:.2f} sweeps/s "
        f"latency_p50={p50 / 1e6:.3f} ms latency_p99={p99 / 1e6:.3f} ms"
    )


if __name__ == "__main__":
    main()
