"""Executes a validated pipeline config task by task."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from loomeit.core.exceptions import LoomeitError
from loomeit.core.log import get_logger
from loomeit.pipeline import converters
from loomeit.pipeline.config import Action, PipelineConfig
from loomeit.pipeline.planner import JobStatus, TaskPlan, plan_task

log = get_logger(__name__)


class PipelineError(LoomeitError):
    """The run could not start (pre-flight failure)."""


@dataclass
class JobResult:
    source: str
    destination: str
    status: str  # "converted" | "skipped" | "failed"
    error: str | None = None
    duration_s: float = 0.0


@dataclass
class TaskResult:
    name: str
    jobs: list[JobResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return bool(self.errors) or any(j.status == "failed" for j in self.jobs)

    def count(self, status: str) -> int:
        return sum(1 for j in self.jobs if j.status == status)


@dataclass
class RunResult:
    run_name: str
    root_dir: str
    tasks: list[TaskResult] = field(default_factory=list)
    not_run: list[str] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return not self.not_run and not any(t.failed for t in self.tasks)

    def to_dict(self) -> dict:
        return {
            "run": self.run_name,
            "root_dir": self.root_dir,
            "success": self.success,
            "not_run": self.not_run,
            "tasks": [
                {
                    "name": t.name,
                    "notes": t.notes,
                    "errors": t.errors,
                    "converted": t.count("converted"),
                    "skipped": t.count("skipped"),
                    "failed": t.count("failed"),
                    "jobs": [vars(j) for j in t.jobs],
                }
                for t in self.tasks
            ],
        }

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")


def run_pipeline(config: PipelineConfig, *, force: bool = False, keep_going: bool = False) -> RunResult:
    """Run all tasks top to bottom.

    Pre-flight (raises :class:`PipelineError` before touching any file): the root
    directory must exist and every needed converter must be registered.
    A task with failures stops the run unless ``keep_going`` is set.
    """
    root = config.project.root_dir
    if not root.is_dir():
        raise PipelineError(f"project.root_dir does not exist: {root}")
    missing = converters.missing_converters(config)
    if missing:
        raise PipelineError("Cannot start run:\n" + "\n".join(f"  - {m}" for m in missing))

    result = RunResult(run_name=config.run.name, root_dir=str(root))
    for position, task in enumerate(config.tasks):
        log.info("[%d/%d] %s", position + 1, len(config.tasks), task.name)
        plan = plan_task(task, root, force=force)
        task_result = _execute_task(plan)
        result.tasks.append(task_result)
        if task_result.failed and not keep_going:
            result.not_run = [t.name for t in config.tasks[position + 1 :]]
            break
    return result


def _execute_task(plan: TaskPlan) -> TaskResult:
    task = plan.task
    outcome = TaskResult(task.name, notes=list(plan.notes), errors=list(plan.errors))
    if plan.errors or task.action is not Action.CONVERT:
        return outcome

    for job in plan.jobs:
        if job.status is JobStatus.SKIP_UP_TO_DATE:
            outcome.jobs.append(JobResult(str(job.source), str(job.destination), "skipped"))
            continue
        outcome.jobs.append(_convert_one(job.source, job.destination, task))
    return outcome


def _convert_one(source: Path, destination: Path, task) -> JobResult:
    converter = converters.get_converter(source.suffix, task.output_extension)
    start = time.perf_counter()
    # Write to a sibling temp name (same extension) so failures never leave a
    # half-written file at the real destination.
    partial = destination.with_name(f"{destination.stem}.partial{destination.suffix}")
    try:
        if converter is None:  # guarded by pre-flight; defensive
            raise PipelineError(f"no converter for {source.suffix} -> .{task.output_extension}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        converter(source, partial, task.options)
        if not partial.is_file():
            raise PipelineError("converter reported success but wrote no file")
        os.replace(partial, destination)
        status, error = "converted", None
        log.info("converted %s -> %s", source.name, destination.name)
    except Exception as exc:
        partial.unlink(missing_ok=True)
        status, error = "failed", f"{type(exc).__name__}: {exc}"
        log.error("failed %s: %s", source.name, error)
    return JobResult(str(source), str(destination), status, error, round(time.perf_counter() - start, 4))
