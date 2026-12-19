"""DCC-neutral contract used by the pipeline layer (no DCC imports here)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, runtime_checkable


@runtime_checkable
class SceneAdapter(Protocol):
    """A context-managed session able to open/save scenes headlessly."""

    def __enter__(self) -> "SceneAdapter": ...

    def __exit__(self, exc_type, exc, tb) -> None: ...

    def open_scene(self, path: Path) -> None: ...

    def save_scene(self) -> None: ...


#: An operation takes keyword options and returns a JSON-friendly summary.
Operation = Callable[..., Any]
OperationRegistry = Mapping[str, Operation]
