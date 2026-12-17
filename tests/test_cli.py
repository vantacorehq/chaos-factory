import json

from chaos_factory.cli import main

SCENARIO = {
    "name": "cli-check",
    "duration_seconds": 3,
    "request_rate_per_second": 4,
    "service": {"capacity_per_second": 4, "base_latency_ms": 12},
    "faults": [],
}


def test_validate_command(tmp_path, capsys) -> None:
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(SCENARIO), encoding="utf-8")
    assert main(["validate", str(scenario)]) == 0
    assert "VALID: cli-check" in capsys.readouterr().out


def test_run_inspect_and_replay_commands(tmp_path, capsys) -> None:
    scenario = tmp_path / "scenario.json"
    report = tmp_path / "report.json"
    replay = tmp_path / "replay.json"
    scenario.write_text(json.dumps(SCENARIO), encoding="utf-8")

    assert main(["run", str(scenario), "--seed", "19", "--output", str(report)]) == 0
    run_output = capsys.readouterr().out
    assert "Resilience score" in run_output
    assert report.exists()

    assert main(["inspect", str(report)]) == 0
    assert "Experiment: cli-check" in capsys.readouterr().out

    assert main(["replay", str(report), "--output", str(replay)]) == 0
    replay_output = capsys.readouterr().out
    assert "Replay report written" in replay_output
    original_data = json.loads(report.read_text(encoding="utf-8"))
    replay_data = json.loads(replay.read_text(encoding="utf-8"))
    assert original_data["samples"] == replay_data["samples"]
    assert original_data["events"] == replay_data["events"]


def test_sweep_command_writes_distribution_report(tmp_path, capsys) -> None:
    scenario = tmp_path / "scenario.json"
    output = tmp_path / "nested" / "sweep.json"
    scenario.write_text(json.dumps(SCENARIO), encoding="utf-8")
    sweep_args = ["sweep", str(scenario), "--seed", "30", "--runs", "8", "--output", str(output)]
    assert main(sweep_args) == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["runs"] == 8
    assert result["seed_start"] == 30
    assert "population_stddev" in result["metrics"]["availability"]
    assert "Runs: 8" in capsys.readouterr().out


def test_invalid_scenario_returns_error_code(tmp_path, capsys) -> None:
    scenario = tmp_path / "invalid.json"
    scenario.write_text("{}", encoding="utf-8")
    assert main(["validate", str(scenario)]) == 2
    assert "error:" in capsys.readouterr().err


def test_invalid_report_returns_error_code(tmp_path, capsys) -> None:
    report = tmp_path / "invalid-report.json"
    report.write_text("{", encoding="utf-8")
    assert main(["inspect", str(report)]) == 2
    assert "error:" in capsys.readouterr().err
