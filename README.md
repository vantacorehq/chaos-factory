# CHAOS FACTORY

**Deterministic resilience experiments. Reproducible failures. Measurable recovery.**

CHAOS FACTORY is a local-first chaos engineering laboratory. It runs bounded fault experiments against an in-process service model, records telemetry, scores resilience, and produces replayable JSON reports.

> The initial release is deliberately simulation-only: experiments never target external hosts, production services, or arbitrary processes.

## What it does

- **Deterministic experiments** — the same scenario and seed produce the same event stream.
- **Fault injection** — controlled latency, request loss, and capacity pressure in a local service model.
- **Resilience scoring** — availability, successful throughput, latency percentiles, and recovery state.
- **Replay** — persist a run and reproduce it from its scenario and seed.
- **Machine-readable reports** — stable JSON output for CI and further analysis.
- **Strict validation** — invalid rates, durations, and scenario values fail before a run starts.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install -e ".[dev]"
chaos-factory run examples/baseline.json --seed 42 --output run.json
chaos-factory replay run.json
chaos-factory inspect run.json
```

No network access or external service is required.

## Example scenario

```json
{
  "name": "checkout-under-pressure",
  "duration_seconds": 20,
  "request_rate_per_second": 25,
  "service": {
    "capacity_per_second": 30,
    "base_latency_ms": 35
  },
  "faults": [
    {
      "kind": "latency",
      "start_second": 5,
      "end_second": 12,
      "value": 120
    },
    {
      "kind": "request_loss",
      "start_second": 8,
      "end_second": 14,
      "value": 0.08
    }
  ]
}
```

## CLI

| Command | Purpose |
| --- | --- |
| `run SCENARIO` | Execute a deterministic local experiment |
| `replay REPORT` | Re-run using the saved scenario and seed |
| `inspect REPORT` | Print a concise report summary |
| `validate SCENARIO` | Validate scenario structure without running it |

Use `--help` on the root command or any subcommand for all options.

## Experiment model

Each simulated second generates a bounded number of requests. The engine applies the active fault schedule, models service capacity and latency, and records outcomes. A seeded pseudo-random generator makes request loss reproducible. No sockets, shell commands, remote agents, or host-level fault controls are used.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
mypy src
```

## Project layout

- `src/chaos_factory/` — scenario validation, simulation, reporting, replay, CLI.
- `tests/` — unit and end-to-end tests.
- `examples/` — runnable experiment definitions.
- `.github/workflows/ci.yml` — lint, type-check, and test pipeline.

## Design principles

1. Safe by default: simulation-only execution.
2. Reproducible: scenario + seed define the experiment.
3. Observable: every run emits structured metrics and events.
4. Strict: malformed inputs are rejected, not silently repaired.
5. Small core: no runtime service dependencies.

## License

MIT
