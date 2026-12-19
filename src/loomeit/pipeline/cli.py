"""Command line entry point.

Example (inside mayapy)::

    mayapy -m loomeit.pipeline.cli --root /studio/assets --operation reset_shaders --save
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from loomeit.core.log import configure_logging
from loomeit.pipeline import registry
from loomeit.pipeline.batch import run_batch
from loomeit.pipeline.discovery import DEFAULT_EXTENSIONS, find_scenes


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="loomeit-batch", description="Run a loomeit operation over scenes.")
    p.add_argument("--dcc", default="maya", help="Target DCC (default: maya)")
    p.add_argument("--operation", required=True, help="Operation name, e.g. reset_shaders")
    p.add_argument("--root", action="append", required=True, help="Scene file or directory (repeatable)")
    p.add_argument("--ext", action="append", help="File extension filter (repeatable)")
    p.add_argument("--no-recursive", action="store_true", help="Do not recurse into sub-directories")
    p.add_argument("--save", action="store_true", help="Save each scene after the operation")
    p.add_argument("--stop-on-error", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="List scenes without opening them")
    p.add_argument("--report", help="Write a JSON report to this path")
    p.add_argument("-v", "--verbose", action="store_true")
    return p


def collect_scenes(roots, extensions, recursive: bool) -> list[Path]:
    scenes: list[Path] = []
    for root in roots:
        path = Path(root)
        if path.is_file():
            scenes.append(path)
        else:
            scenes.extend(find_scenes(path, extensions=extensions, recursive=recursive))
    return scenes


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    log = configure_logging(logging.DEBUG if args.verbose else logging.INFO)

    extensions = args.ext or DEFAULT_EXTENSIONS.get(args.dcc, (".ma", ".mb"))
    scenes = collect_scenes(args.root, extensions, recursive=not args.no_recursive)
    log.info("Found %d scene(s)", len(scenes))

    if args.dry_run:
        for scene in scenes:
            print(scene)
        return 0

    with registry.get_adapter(args.dcc) as adapter:
        operation = registry.get_operation(args.dcc, args.operation)
        report = run_batch(
            adapter,
            scenes,
            operation,
            operation_name=args.operation,
            save=args.save,
            stop_on_error=args.stop_on_error,
        )

    if args.report:
        report.write_json(args.report)
    log.info("Done: %d ok, %d failed", report.succeeded, report.failed)
    return 0 if report.success else 1


if __name__ == "__main__":
    sys.exit(main())
