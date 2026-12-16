"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from chaos_factory.engine import replay_data, run_experiment
from chaos_factory.reporting import format_summary, load_report, save_report
from chaos_factory.scenario import ScenarioError, load_scenario


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chaos-factory",
        description="Run deterministic chaos experiments in a local service simulation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="execute a scenario")
    run.add_argument("scenario", type=Path)
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--output", type=Path, default=Path("chaos-report.json"))

    replay = sub.add_parser("replay", help="reproduce an experiment from a report")
    replay.add_argument("report", type=Path)
    replay.add_argument("--output", type=Path)

    inspect = sub.add_parser("inspect", help="summarize a report")
    inspect.add_argument("report", type=Path)

    validate = sub.add_parser("validate", help="validate a scenario")
    validate.add_argument("scenario", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "validate":
            scenario = load_scenario(args.scenario)
            print(f"VALID: {scenario.name} ({scenario.duration_seconds}s)")
            return 0

        if args.command == "run":
            scenario = load_scenario(args.scenario)
            report = run_experiment(scenario, args.seed)
            save_report(report, args.output)
            print(format_summary(report.to_dict()))
            print(f"Report written to {args.output}")
            return 0

        if args.command == "replay":
            stored = load_report(args.report)
            scenario, seed = replay_data(stored)
            report = run_experiment(scenario, seed)
            if args.output:
                save_report(report, args.output)
                print(f"Replay report written to {args.output}")
            print(format_summary(report.to_dict()))
            return 0

        if args.command == "inspect":
            print(format_summary(load_report(args.report)))
            return 0
    except (ScenarioError, ValueError, OSError, KeyError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
