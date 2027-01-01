# CHAOS FACTORY

[![CI](https://github.com/vantacorehq/chaos-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/vantacorehq/chaos-factory/actions/workflows/ci.yml) ![Languages: 6](https://img.shields.io/badge/Languages-6-5D4F85) ![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![License: MIT](https://img.shields.io/badge/License-MIT-8A7BDA)

<p align="center">
  <img src="docs/architecture.svg" alt="Deterministic resilience experiment" width="100%">
</p>

[![CI](https://github.com/VantaCoreHQ/chaos-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/VantaCoreHQ/chaos-factory/actions/workflows/ci.yml) [![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A local-first, deterministic resilience lab. Run deterministic fault-injection experiments, inspect telemetry, and replay experiments from JSON reports.

![CHAOS FACTORY animated experiment walkthrough](docs/chaos-factory-demo.gif)

**Safety:** simulation only. No external hosts, production services, or networks are contacted.

## Languages

| Language | Working component |
| --- | --- |
| Python | Scenario engine, CLI, reports and replay |
| Rust | Seeded random generator and experiment primitives |
| C | Bounded queue model and executable |
| C++ | Seeded workload simulator and executable |
| Go | Strict telemetry validation and aggregation CLI |
| TypeScript | Browser report viewer and JSON validation |

All six components contain executable source. The repository's language breakdown is shown in GitHub's **Languages** panel on the repository overview; it is not a separate project tab.

## Run

Requirements: Python 3.11+, Rust stable, Go 1.22+, CMake, a C/C++ compiler, Node.js 22+, and GNU Make.

```bash
python -m venv .venv
. .venv/bin/activate
make check
make demo
```

Windows PowerShell activation: `.venv\Scripts\Activate.ps1`.

- `make check` installs Python/TypeScript dependencies, then runs every language's tests and build checks.
- `make demo` runs each executable and sends a real Python-generated report through the Go telemetry validator.
- `make web` builds the browser viewer and serves it at `http://localhost:8000`.

## Run one component

```bash
# Python end-to-end engine
python -m pip install -e ".[dev]"
chaos-factory run examples/degraded-checkout.json --seed 42 --output run.json
chaos-factory inspect run.json
chaos-factory replay run.json --output replay.json

# Multi-seed robustness sweep (100 deterministic seeds)
chaos-factory sweep examples/degraded-checkout.json --seed 42 --runs 100 --output sweep.json
python bench_sweep.py

# Rust
cargo run --manifest-path crates/experiment-core/Cargo.toml -- 30 5 15 42

# C
cmake -S native/c -B build/c && cmake --build build/c
./build/c/cf-queue 5 8 3

# C++
cmake -S native/cpp -B build/cpp && cmake --build build/cpp
./build/cpp/cf-workload 1000 800 0.05 42

# Go (after creating run.json with Python)
cd go/telemetry && go run ./cmd/telemetry ../../run.json

# TypeScript
cd web && npm install && npm test
```

## Report format

The Python engine writes JSON containing the scenario, seed, per-second samples, fault events and aggregate metrics. The `sweep` command evaluates a contiguous seed range (1–1,000 runs) and reports min/mean/median/P95/P99/max plus population standard deviation for availability, latency, dropped requests and resilience score. A 20-million-request execution envelope prevents accidental runaway local workloads. The sweep is deterministic and emits a separate JSON artifact. Go independently validates the complete report envelope and sample invariants, then emits an aggregate summary. The TypeScript viewer opens reports locally in the browser; files are not uploaded.

## License

MIT
