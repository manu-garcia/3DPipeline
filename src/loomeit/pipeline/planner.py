"""Turns a validated config into concrete per-file jobs (no side effects).

Tasks run sequentially, so a later task may read files an earlier task has not
produced *yet* (e.g. in a dry run). ``plan_task`` therefore accepts ``pending``:
the destination paths earlier tasks are going to create.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Collection

from loomeit.pipeline import converters
from loomeit.pipeline.config import PipelineConfig, TaskConfig
from loomeit.pipeline.discovery import find_scenes


class JobStatus(StrEnum):
    CONVERT = "convert"
    SKIP_UP_TO_DATE = "skip"


@dataclass(frozen=True, slots=True)
class JobPlan:
    source: Path
    destination: Path
    status: JobStatus
    #: True when the source does not exist yet (produced by an earlier task).
    source_is_planned: bool = False


@dataclass(frozen=True, slots=True)
class TaskPlan:
    task: TaskConfig
    input_path: Path
    output_path: Path
    jobs: tuple[JobPlan, ...]
    notes: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()

    @property
    def to_convert(self) -> int:
        return sum(1 for j in self.jobs if j.status is JobStatus.CONVERT)

    @property
    def up_to_date(self) -> int:
        return sum(1 for j in self.jobs if j.status is JobStatus.SKIP_UP_TO_DATE)


@dataclass(frozen=True, slots=True)
class RunPlan:
    run_name: str
    root_dir: Path
    tasks: tuple[TaskPlan, ...]
    problems: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.problems


def _is_under(path: Path, directory: Path, recursive: bool) -> bool:
    return directory in path.parents if recursive else path.parent == directory


def plan_task(
    task: TaskConfig,
    root: Path,
    *,
    pending: Collection[Path] = frozenset(),
    force: bool = False,
) -> TaskPlan:
    """Plan one task against the real file system plus ``pending`` virtual files."""
    input_path = root / task.input_dir
    output_path = root / task.output_dir
    suffixes = {f".{e}" for e in task.input_extensions}
    notes: list[str] = []
    errors: list[str] = []

    real = (
        set(find_scenes(input_path, extensions=suffixes, recursive=task.recursive))
        if input_path.is_dir()
        else set()
    )
    planned = {
        p
        for p in pending
        if p.suffix.lower() in suffixes and _is_under(p, input_path, task.recursive)
    } - real

    if not input_path.is_dir() and not planned:
        notes.append(f"input directory does not exist: {task.input_dir.as_posix()}")
    elif not real and not planned:
        notes.append("no input files matched")

    by_destination: dict[Path, list[Path]] = {}
    for source in sorted(real | planned):
        relative = source.relative_to(input_path)
        destination = output_path / relative.with_suffix(f".{task.output_extension}")
        by_destination.setdefault(destination, []).append(source)

    jobs: list[JobPlan] = []
    for destination, sources in by_destination.items():
        if len(sources) > 1:
            names = ", ".join(s.name for s in sources)
            errors.append(f"output collision: {names} all map to {destination.name}")
            continue
        source = sources[0]
        is_planned = source in planned
        up_to_date = (
            not force
            and not is_planned
            and destination.is_file()
            and destination.stat().st_mtime >= source.stat().st_mtime
        )
        jobs.append(
            JobPlan(
                source,
                destination,
                JobStatus.SKIP_UP_TO_DATE if up_to_date else JobStatus.CONVERT,
                source_is_planned=is_planned,
            )
        )

    return TaskPlan(task, input_path, output_path, tuple(jobs), tuple(notes), tuple(errors))


def plan_run(config: PipelineConfig, *, force: bool = False) -> RunPlan:
    """Plan every task in order, feeding each task's outputs to the next (dry-run view)."""
    root = config.project.root_dir
    problems: list[str] = []
    if not root.is_dir():
        problems.append(f"project.root_dir does not exist: {root}")
    problems.extend(converters.missing_converters(config))

    pending: set[Path] = set()
    plans: list[TaskPlan] = []
    for task in config.tasks:
        plan = plan_task(task, root, pending=pending, force=force)
        plans.append(plan)
        pending.update(job.destination for job in plan.jobs)
        problems.extend(f"task '{task.name}': {e}" for e in plan.errors)

    return RunPlan(config.run.name, root, tuple(plans), tuple(problems))
