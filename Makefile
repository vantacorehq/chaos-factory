.PHONY: check demo readme-demo check-python check-rust check-go check-native check-typescript

PYTHON ?= python
CMAKE ?= cmake
GO ?= go
NPM ?= npm
CARGO ?= cargo

check: check-python check-rust check-go check-native check-typescript

check-python:
	$(PYTHON) -m pip install -e ".[dev]"
	ruff check .
	ruff format --check src/chaos_factory/cli.py src/chaos_factory/scenario.py src/chaos_factory/sweep.py tests/test_cli.py tests/test_scenario.py tests/test_sweep.py
	mypy src
	pytest --cov=chaos_factory --cov-report=term-missing --cov-fail-under=85

check-rust:
	$(CARGO) fmt --manifest-path crates/experiment-core/Cargo.toml -- --check
	$(CARGO) test --manifest-path crates/experiment-core/Cargo.toml
	$(CARGO) run --quiet --manifest-path crates/experiment-core/Cargo.toml -- 30 5 15 42

check-go:
	cd go/telemetry && $(GO) test -race -cover ./...

check-native:
	$(CMAKE) -S native/c -B build/c
	$(CMAKE) --build build/c --parallel
	ctest --test-dir build/c --output-on-failure
	./build/c/cf-queue 5 8 3
	$(CMAKE) -S native/cpp -B build/cpp
	$(CMAKE) --build build/cpp --parallel
	ctest --test-dir build/cpp --output-on-failure
	./build/cpp/cf-workload 100 80 0.1 42

check-typescript:
	cd web && $(NPM) install --no-audit --no-fund
	cd web && $(NPM) test

web:
	cd web && $(NPM) install --no-audit --no-fund
	cd web && $(NPM) run build
	cd web && $(PYTHON) -m http.server 8000

readme-demo:
	$(PYTHON) -m pip install pillow
	$(PYTHON) scripts/render_readme_demo.py

demo:
	mkdir -p build
	$(PYTHON) -m pip install -e .
	chaos-factory run examples/degraded-checkout.json --seed 42 --output build/demo-report.json
	chaos-factory sweep examples/degraded-checkout.json --seed 42 --runs 100 --output build/demo-sweep.json
	$(CARGO) run --quiet --manifest-path crates/experiment-core/Cargo.toml -- 30 5 15 42
	$(CMAKE) -S native/c -B build/c
	$(CMAKE) --build build/c --parallel
	./build/c/cf-queue 5 8 3
	$(CMAKE) -S native/cpp -B build/cpp
	$(CMAKE) --build build/cpp --parallel
	./build/cpp/cf-workload 1000 800 0.05 42
	cd go/telemetry && $(GO) run ./cmd/telemetry ../../build/demo-report.json
	cd web && $(NPM) install --no-audit --no-fund && $(NPM) test
