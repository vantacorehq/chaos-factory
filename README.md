# CHAOS FACTORY

**A polyglot resilience engineering lab. Deterministic experiments. Reproducible telemetry.**

CHAOS FACTORY is a local-first chaos engineering platform built from six cooperating language modules. It models bounded faults against a simulated service, measures the resulting behavior, and produces replayable JSON reports.

> **Safety boundary:** this release is simulation-only. It does not inject faults into external hosts, production systems, arbitrary processes, or networks.

## Architecture

| Language | Module | Responsibility |
| --- | --- | --- |
| Rust | `crates/experiment-core` | Deterministic random stream, experiment windows, bounded capacity primitives |
| C | `native/c` | Low-level bounded queue model with explicit admission and rejection accounting |
| C++ | `native/cpp` | Seeded workload simulator and JSON-lines-compatible CLI output |
| Go | `go/telemetry` | Strict telemetry decoding, invariant validation, aggregate metrics |
| Python | `src/chaos_factory` | Scenario validation, experiment orchestration, report persistence, replay, CLI |
| TypeScript | `web` | Browser-based report viewer with schema and consistency checks |

The modules have distinct, testable responsibilities; they are not language-labelled placeholders.

## Python engine quick start

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
chaos-factory validate examples/degraded-checkout.json
chaos-factory run examples/degraded-checkout.json --seed 42 --output run.json
chaos-factory inspect run.json
chaos-factory replay run.json --output replay.json
```

On Windows PowerShell, activate with `.venv\\Scripts\\Activate.ps1`.

## Run each language module

### Rust — deterministic experiment primitives

```bash
cargo test --manifest-path crates/experiment-core/Cargo.toml
cargo run --manifest-path crates/experiment-core/Cargo.toml -- 30 5 15 42
```

### C — bounded queue/resource model

```bash
cmake -S native/c -B build/c
cmake --build build/c
ctest --test-dir build/c --output-on-failure
./build/c/cf-queue 5 8 3
```

### C++ — deterministic workload simulator

```bash
cmake -S native/cpp -B build/cpp
cmake --build build/cpp
ctest --test-dir build/cpp --output-on-failure
./build/cpp/cf-workload 1000 800 0.05 42
```

The CLI prints a JSON result containing offered, accepted, and dropped request counts. The Go telemetry command reads a Python engine report and independently validates and aggregates its per-second samples.

### Go — telemetry validation and aggregation

```bash
cd go/telemetry
go test -race -cover ./...
go run ./cmd/telemetry ../../run.json
```

### TypeScript — report console

```bash
cd web
npm install
npm run typecheck
npm test
```

Serve the `web/` directory with any static HTTP server and open `index.html`. Choose a report JSON file; parsing happens locally in the browser and the file is not uploaded.

### Rust CLI output

The Rust executable validates a bounded experiment window and emits deterministic seeded draws as JSON. The C executable models queue admission and draining, returning accepted, rejected, drained, and remaining counts. Both are runnable locally and covered by CI.

## Python scenario format

```json
{
  "name": "checkout-under-pressure",
  "duration_seconds": 30,
  "request_rate_per_second": 40,
  "service": {
    "capacity_per_second": 36,
    "base_latency_ms": 42
  },
  "faults": [
    { "kind": "latency", "start_second": 5, "end_second": 15, "value": 110 },
    { "kind": "request_loss", "start_second": 10, "end_second": 20, "value": 0.06 },
    { "kind": "capacity", "start_second": 14, "end_second": 23, "value": 0.55 }
  ]
}
```

Supported fault kinds are `latency` (additional milliseconds), `request_loss` (probability from 0 to 1), and `capacity` (capacity multiplier from 0.01 to 1). Time windows are half-open: start is included, end is excluded.

## Quality gates

GitHub Actions tests Python across 3.11–3.13 and separately compiles/tests Rust, Go, C, C++, and TypeScript. The CI workflow is the source of truth for supported build checks.

## Design principles

1. Safe by default: simulation-only execution.
2. Reproducible: scenario and seed define a run.
3. Observable: reports contain samples, events, and aggregate metrics.
4. Strict: malformed input and inconsistent telemetry are rejected.
5. Modular: each language component owns a clear engineering responsibility.

## License

MIT
