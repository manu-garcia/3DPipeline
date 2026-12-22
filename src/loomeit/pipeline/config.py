"""Typed model, parser and validator for the pipeline TOML configuration.

The frozen dataclasses in this module ARE the schema: the parser derives its list
of allowed keys from their fields, and ``docs/pipeline-config.md`` is checked
against them by the test-suite. To add a config field, add it to the dataclass,
handle it in the matching ``_parse_*`` function and document it.

Validation never stops at the first problem: every issue found is collected and
reported together in a single :class:`ConfigError`.
"""
from __future__ import annotations

import difflib
import re
import tomllib
from dataclasses import dataclass, field, fields
from enum import StrEnum
from pathlib import Path, PureWindowsPath
from types import MappingProxyType
from typing import Any, Mapping

from loomeit.core.exceptions import LoomeitError

#: Source sub-folder used when a task omits ``input_dir``.
DEFAULT_INPUT_DIR = "master"

_EXTENSION_RE = re.compile(r"^[A-Za-z0-9_+\-]+$")
_SEPARATORS = re.compile(r"[\\/]+")


# --------------------------------------------------------------------------- model
class Action(StrEnum):
    """Operations a task may request. Add a member to introduce a new action."""

    CONVERT = "convert"


@dataclass(frozen=True, slots=True)
class RunConfig:
    """Identity of this pipeline run (``[run]``).

    Attributes:
        name: Label for this run; shown in CLI output and written to reports.
    """

    name: str


@dataclass(frozen=True, slots=True)
class ProjectConfig:
    """Global project settings (``[project]``).

    Attributes:
        root_dir: Base directory containing the asset sub-folders. A relative path
            is resolved against the directory holding the config file.
    """

    root_dir: Path


@dataclass(frozen=True, slots=True)
class TaskConfig:
    """One sequential pipeline step (``[[tasks]]``).

    Attributes:
        name: Human-readable label (unique within the file).
        action: Operation to execute.
        output_dir: Destination sub-folder, relative to ``project.root_dir``.
        input_extensions: Extensions to match, lower-case, no dot or wildcard.
        output_extension: Extension of generated files, lower-case, no dot.
        input_dir: Source sub-folder relative to ``project.root_dir``
            (default ``"master"``).
        recursive: Scan nested sub-directories of ``input_dir``.
        options: Free-form, action/extension specific parameters (``[tasks.options]``).
    """

    name: str
    action: Action
    output_dir: Path
    input_extensions: tuple[str, ...]
    output_extension: str
    input_dir: Path = Path(DEFAULT_INPUT_DIR)
    recursive: bool = False
    options: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    """The whole validated configuration file."""

    run: RunConfig
    project: ProjectConfig
    tasks: tuple[TaskConfig, ...]


class ConfigError(LoomeitError):
    """The config file could not be read or failed validation."""

    def __init__(self, source: str, problems: list[str]) -> None:
        self.source = source
        self.problems = list(problems)
        lines = "\n".join(f"  - {p}" for p in self.problems)
        super().__init__(f"Invalid pipeline config '{source}':\n{lines}")


# ----------------------------------------------------------------------- public API
def load_config(path: str | Path) -> PipelineConfig:
    """Read, parse and validate a TOML config file."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(str(path), [f"cannot read file: {exc}"]) from exc
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(str(path), [f"TOML syntax error: {exc}"]) from exc
    return parse_config(raw, source=str(path), base_dir=path.resolve().parent)


def parse_config(
    raw: Mapping[str, Any], *, source: str = "<config>", base_dir: Path | None = None
) -> PipelineConfig:
    """Validate an already-decoded TOML mapping."""
    problems = _Problems()
    _reject_unknown(raw, _names(PipelineConfig), "", problems)

    run = _parse_run(raw, problems)
    project = _parse_project(raw, base_dir, problems)
    tasks = _parse_tasks(raw, problems)

    if problems or run is None or project is None or tasks is None:
        raise ConfigError(source, problems)
    return PipelineConfig(run=run, project=project, tasks=tuple(tasks))


# ----------------------------------------------------------------------- internals
class _Problems(list):
    def add(self, where: str, message: str) -> None:
        self.append(f"{where}: {message}" if where else message)


def _names(cls: type) -> set[str]:
    return {f.name for f in fields(cls)}


def _reject_unknown(table: Mapping[str, Any], allowed: set[str], where: str, problems: _Problems) -> None:
    for key in sorted(set(table) - allowed):
        hint = difflib.get_close_matches(key, sorted(allowed), n=1)
        suffix = f" (did you mean '{hint[0]}'?)" if hint else f" (allowed: {', '.join(sorted(allowed))})"
        problems.add(f"{where}.{key}" if where else key, f"unknown key{suffix}")


def _get_string(table: Mapping[str, Any], key: str, where: str, problems: _Problems, *, required: bool = True) -> str | None:
    if key not in table:
        if required:
            problems.add(f"{where}.{key}", "is required")
        return None
    value = table[key]
    if not isinstance(value, str) or not value.strip():
        problems.add(f"{where}.{key}", f"must be a non-empty string (got {value!r})")
        return None
    return value


def _get_bool(table: Mapping[str, Any], key: str, where: str, problems: _Problems, *, default: bool) -> bool:
    if key not in table:
        return default
    value = table[key]
    if not isinstance(value, bool):
        problems.add(f"{where}.{key}", f"must be true or false (got {value!r})")
        return default
    return value


def _check_extension(value: object, where: str, problems: _Problems) -> str | None:
    if not isinstance(value, str) or not _EXTENSION_RE.match(value):
        problems.add(
            where,
            f"{value!r} is not a valid extension (use e.g. \"ma\": no leading dot, wildcard or spaces)",
        )
        return None
    return value.lower()


def _get_extensions(table: Mapping[str, Any], key: str, where: str, problems: _Problems) -> tuple[str, ...] | None:
    if key not in table:
        problems.add(f"{where}.{key}", "is required")
        return None
    value = table[key]
    if not isinstance(value, list) or not value:
        problems.add(f"{where}.{key}", f"must be a non-empty array of strings (got {value!r})")
        return None
    cleaned = [_check_extension(item, f"{where}.{key}", problems) for item in value]
    if any(item is None for item in cleaned):
        return None
    return tuple(dict.fromkeys(cleaned))  # de-duplicate, keep order


def _get_relative_dir(table: Mapping[str, Any], key: str, where: str, problems: _Problems, *, required: bool) -> Path | None:
    raw = _get_string(table, key, where, problems, required=required)
    if raw is None:
        return None
    parts = [p for p in _SEPARATORS.split(raw) if p and p != "."]
    if raw.startswith(("/", "\\")) or PureWindowsPath(raw).drive:
        problems.add(f"{where}.{key}", f"must be relative to project.root_dir (got {raw!r})")
    elif ".." in parts:
        problems.add(f"{where}.{key}", f"must not leave project.root_dir (got {raw!r})")
    elif not parts:
        problems.add(f"{where}.{key}", "must name a sub-folder, not the project root")
    else:
        return Path(*parts)
    return None


def _parse_run(raw: Mapping[str, Any], problems: _Problems) -> RunConfig | None:
    table = raw.get("run")
    if table is None:
        problems.add("run", "missing required table [run]")
        return None
    if not isinstance(table, dict):
        problems.add("run", "must be a table")
        return None
    before = len(problems)
    _reject_unknown(table, _names(RunConfig), "run", problems)
    name = _get_string(table, "name", "run", problems)
    return RunConfig(name=name) if name is not None and len(problems) == before else None


def _parse_project(raw: Mapping[str, Any], base_dir: Path | None, problems: _Problems) -> ProjectConfig | None:
    table = raw.get("project")
    if table is None:
        problems.add("project", "missing required table [project]")
        return None
    if not isinstance(table, dict):
        problems.add("project", "must be a table")
        return None
    before = len(problems)
    _reject_unknown(table, _names(ProjectConfig), "project", problems)
    root = _get_string(table, "root_dir", "project", problems)
    if root is None or len(problems) != before:
        return None
    root_path = Path(root)
    if not root_path.is_absolute() and base_dir is not None:
        root_path = base_dir / root_path
    return ProjectConfig(root_dir=root_path)


def _parse_tasks(raw: Mapping[str, Any], problems: _Problems) -> list[TaskConfig] | None:
    value = raw.get("tasks")
    if value is None:
        problems.add("tasks", "at least one [[tasks]] entry is required")
        return None
    if not isinstance(value, list) or not value or not all(isinstance(t, dict) for t in value):
        problems.add("tasks", "must be an array of tables ([[tasks]])")
        return None
    before = len(problems)
    tasks = [_parse_task(t, i, problems) for i, t in enumerate(value)]

    names = [t.name for t in tasks if t is not None]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        problems.add("tasks", f"task name {dup!r} is used more than once")
    if len(problems) != before or any(t is None for t in tasks):
        return None
    return [t for t in tasks if t is not None]


def _parse_task(raw: Mapping[str, Any], index: int, problems: _Problems) -> TaskConfig | None:
    where = f"tasks[{index}]"
    before = len(problems)
    _reject_unknown(raw, _names(TaskConfig), where, problems)

    name = _get_string(raw, "name", where, problems)
    action_raw = _get_string(raw, "action", where, problems)
    action: Action | None = None
    if action_raw is not None:
        try:
            action = Action(action_raw)
        except ValueError:
            valid = ", ".join(repr(a.value) for a in Action)
            problems.add(f"{where}.action", f"unknown action {action_raw!r} (valid: {valid})")

    input_dir = _get_relative_dir(raw, "input_dir", where, problems, required=False)
    output_dir = _get_relative_dir(raw, "output_dir", where, problems, required=True)
    input_exts = _get_extensions(raw, "input_extensions", where, problems)

    output_ext: str | None = None
    if "output_extension" not in raw:
        problems.add(f"{where}.output_extension", "is required")
    else:
        output_ext = _check_extension(raw["output_extension"], f"{where}.output_extension", problems)

    recursive = _get_bool(raw, "recursive", where, problems, default=False)

    options: Mapping[str, Any] = MappingProxyType({})
    if "options" in raw:
        if isinstance(raw["options"], dict):
            options = MappingProxyType(dict(raw["options"]))
        else:
            problems.add(f"{where}.options", "must be a table ([tasks.options])")

    if len(problems) != before or None in (name, action, output_dir, input_exts, output_ext):
        return None
    assert name and action and output_dir and input_exts and output_ext  # for type-checkers

    effective_input = input_dir or Path(DEFAULT_INPUT_DIR)
    if output_ext in input_exts and (
        effective_input == output_dir or (recursive and effective_input in output_dir.parents)
    ):
        problems.add(
            where,
            f"output_dir '{output_dir.as_posix()}' would be re-scanned as input "
            f"('{effective_input.as_posix()}' already matches '.{output_ext}'); use a different output_dir",
        )
        return None

    return TaskConfig(
        name=name,
        action=action,
        output_dir=output_dir,
        input_extensions=input_exts,
        output_extension=output_ext,
        input_dir=effective_input,
        recursive=recursive,
        options=options,
    )
