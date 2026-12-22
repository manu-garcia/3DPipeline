"""Plain-text rendering of plans and results for the command line."""
from __future__ import annotations

from pathlib import Path

from loomeit.pipeline.planner import JobStatus, RunPlan
from loomeit.pipeline.runner import RunResult

_COLLAPSE_AFTER = 10


def _rel(path: str | Path, root: Path) -> str:
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return str(path)


def render_plan(plan: RunPlan, *, config_path: str | None = None, verbose: bool = False) -> str:
    root = plan.root_dir
    lines = [f"Run: {plan.run_name}  [DRY RUN - nothing will be written]"]
    if config_path:
        lines.append(f"Config: {config_path}")
    lines.append(f"Root:   {root}")

    total = len(plan.tasks)
    for number, tp in enumerate(plan.tasks, start=1):
        task = tp.task
        lines.append("")
        lines.append(f"[{number}/{total}] {task.name}")
        exts = ", ".join(task.input_extensions)
        scope = "recursive" if task.recursive else "top-level only"
        lines.append(
            f"    {task.action.value}: {exts} -> {task.output_extension}  ({scope})"
        )
        lines.append(f"    {task.input_dir.as_posix()}/ -> {task.output_dir.as_posix()}/")
        if task.options:
            lines.append("    options: " + ", ".join(f"{k}={v!r}" for k, v in task.options.items()))

        planned = sum(1 for j in tp.jobs if j.source_is_planned)
        summary = f"    {len(tp.jobs)} file(s): {tp.to_convert} to convert, {tp.up_to_date} up to date"
        if planned:
            summary += f"  ({planned} produced by earlier tasks)"
        lines.append(summary)

        shown = tp.jobs if verbose else tp.jobs[:_COLLAPSE_AFTER]
        for job in shown:
            marker = "~" if job.status is JobStatus.SKIP_UP_TO_DATE else "+"
            suffix = "  (up to date)" if marker == "~" else ""
            lines.append(
                f"      {marker} {_rel(job.source, root)} -> {_rel(job.destination, root)}{suffix}"
            )
        if len(tp.jobs) > len(shown):
            lines.append(f"      ... {len(tp.jobs) - len(shown)} more (use -v to list all)")
        lines.extend(f"    note: {n}" for n in tp.notes)

    lines.append("")
    if plan.problems:
        lines.append(f"{len(plan.problems)} problem(s) would prevent a real run:")
        lines.extend(f"  ! {p}" for p in plan.problems)
    else:
        lines.append("Dry run OK: a real run could start.")
    return "\n".join(lines)


def render_result(result: RunResult) -> str:
    root = Path(result.root_dir)
    lines = [f"Run: {result.run_name}", f"Root: {root}", ""]
    for t in result.tasks:
        lines.append(
            f"- {t.name}: {t.count('converted')} converted, {t.count('skipped')} up to date, "
            f"{t.count('failed')} failed"
        )
        lines.extend(f"    note: {n}" for n in t.notes)
        lines.extend(f"    error: {e}" for e in t.errors)
        for job in t.jobs:
            if job.status == "failed":
                lines.append(f"    FAILED {_rel(job.source, root)}: {job.error}")
    if result.not_run:
        lines.append("")
        lines.append("Not run (earlier task failed; use --keep-going to continue anyway):")
        lines.extend(f"  - {n}" for n in result.not_run)
    lines.append("")
    lines.append("Run succeeded." if result.success else "Run finished with failures.")
    return "\n".join(lines)
