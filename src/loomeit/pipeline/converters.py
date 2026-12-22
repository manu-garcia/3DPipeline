"""Registry of file converters used by the ``convert`` action.

A converter turns one source file into one destination file. Backends that need
a DCC (e.g. Maya -> USD via mayapy, USD -> Blender via ``blender --background``)
register themselves here, typically by launching that DCC headlessly.

Register one with the decorator::

    @register_converter("ma", "usd")
    @register_converter("mb", "usd")
    def maya_to_usd(source: Path, destination: Path, options: Mapping[str, Any]) -> None:
        ...  # must write the file at ``destination``; raise on failure

No converters ship yet: runs that need an unregistered pair fail in pre-flight,
before any file is touched.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping

from loomeit.pipeline.config import PipelineConfig

Converter = Callable[[Path, Path, Mapping[str, Any]], None]

_REGISTRY: dict[tuple[str, str], Converter] = {}


def register_converter(input_extension: str, output_extension: str) -> Callable[[Converter], Converter]:
    """Class/function decorator registering a converter for one extension pair."""
    key = (input_extension.lower().lstrip("."), output_extension.lower().lstrip("."))

    def decorator(func: Converter) -> Converter:
        _REGISTRY[key] = func
        return func

    return decorator


def get_converter(input_extension: str, output_extension: str) -> Converter | None:
    return _REGISTRY.get((input_extension.lower().lstrip("."), output_extension.lower().lstrip(".")))


def registered_pairs() -> list[tuple[str, str]]:
    return sorted(_REGISTRY)


def missing_converters(config: PipelineConfig) -> list[str]:
    """Return one message per (task, input extension) without a registered converter."""
    problems = []
    for task in config.tasks:
        for ext in task.input_extensions:
            if get_converter(ext, task.output_extension) is None:
                problems.append(
                    f"task '{task.name}': no converter registered for .{ext} -> .{task.output_extension}"
                )
    return problems
