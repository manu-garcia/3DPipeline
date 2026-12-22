"""``loomeit`` command line interface.

    uv run loomeit run --config pipeline.toml --dry-run
    uv run loomeit run -c pipeline.toml
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import sys
from pathlib import Path

from loomeit import __version__
from loomeit.core.log import configure_logging
from loomeit.pipeline.config import ConfigError, load_config
from loomeit.pipeline.planner import plan_run
from loomeit.pipeline.render import render_plan, render_result
from loomeit.pipeline.runner import PipelineError, run_pipeline

EXIT_OK = 0
EXIT_FAILED = 1  # run/plan problems
EXIT_CONFIG = 2  # config unreadable or invalid


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="loomeit", description="loomeit pipeline tools")
    parser.add_argument("--version", action="version", version=f"loomeit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run the tasks defined in a pipeline TOML file")
    run.add_argument("-c", "--config", required=True, type=Path, help="Path to the pipeline TOML file")
    run.add_argument(
        "-n", "--dry-run", action="store_true",
        help="Validate and show what would happen (including chained task outputs); write nothing",
    )
    run.add_argument("--root-dir", type=Path, help="Override [project] root_dir")
    run.add_argument("--force", action="store_true", help="Reconvert even if the output is up to date")
    run.add_argument("--keep-going", action="store_true", help="Continue with later tasks after a task fails")
    run.add_argument("--report", type=Path, help="Write a JSON report (plan for --dry-run, result otherwise)")
    run.add_argument("-v", "--verbose", action="store_true", help="Verbose logging and full file lists")
    return parser


def _run_command(args: argparse.Namespace) -> int:
    configure_logging(logging.DEBUG if args.verbose else logging.INFO)
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return EXIT_CONFIG

    if args.root_dir is not None:
        config = dataclasses.replace(
            config, project=dataclasses.replace(config.project, root_dir=args.root_dir.resolve())
        )

    if args.dry_run:
        plan = plan_run(config, force=args.force)
        print(render_plan(plan, config_path=str(args.config), verbose=args.verbose))
        if args.report:
            args.report.write_text(json.dumps(_plan_to_dict(plan), indent=2), encoding="utf-8")
        return EXIT_OK if plan.ok else EXIT_FAILED

    try:
        result = run_pipeline(config, force=args.force, keep_going=args.keep_going)
    except PipelineError as exc:
        print(exc, file=sys.stderr)
        return EXIT_FAILED
    print(render_result(result))
    if args.report:
        result.write_json(args.report)
    return EXIT_OK if result.success else EXIT_FAILED


def _plan_to_dict(plan) -> dict:
    return {
        "run": plan.run_name,
        "root_dir": str(plan.root_dir),
        "ok": plan.ok,
        "problems": list(plan.problems),
        "tasks": [
            {
                "name": tp.task.name,
                "notes": list(tp.notes),
                "jobs": [
                    {"source": str(j.source), "destination": str(j.destination), "status": j.status.value}
                    for j in tp.jobs
                ],
            }
            for tp in plan.tasks
        ],
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return _run_command(args)
    return EXIT_CONFIG  # unreachable: subparser is required


if __name__ == "__main__":
    sys.exit(main())
