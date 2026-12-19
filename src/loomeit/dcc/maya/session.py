"""Headless Maya session (mayapy) implementing ``loomeit.dcc.base.SceneAdapter``."""
from __future__ import annotations

from pathlib import Path

from loomeit.core.exceptions import DCCNotAvailableError, SceneOperationError
from loomeit.core.log import get_logger

log = get_logger(__name__)


class MayaSession:
    """Initialises ``maya.standalone`` (if needed) and opens/saves scenes."""

    def __init__(self, initialize_standalone: bool = True) -> None:
        self._initialize = initialize_standalone
        self._owns_standalone = False

    def __enter__(self) -> "MayaSession":
        try:
            import maya.standalone  # noqa: F401
        except ImportError as exc:
            raise DCCNotAvailableError("maya is not importable; run with mayapy") from exc
        if self._initialize:
            try:
                maya.standalone.initialize(name="python")
                self._owns_standalone = True
            except Exception as exc:  # already initialised inside a running Maya
                log.debug("standalone.initialize skipped: %s", exc)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._owns_standalone:
            import maya.standalone

            maya.standalone.uninitialize()
            self._owns_standalone = False

    def open_scene(self, path: Path) -> None:
        from maya import cmds

        try:
            cmds.file(str(path), open=True, force=True, ignoreVersion=True, prompt=False)
        except Exception as exc:
            raise SceneOperationError(f"Failed to open {path}: {exc}") from exc

    def save_scene(self) -> None:
        from maya import cmds

        name = cmds.file(query=True, sceneName=True) or ""
        file_type = "mayaBinary" if name.lower().endswith(".mb") else "mayaAscii"
        try:
            cmds.file(save=True, force=True, type=file_type, prompt=False)
        except Exception as exc:
            raise SceneOperationError(f"Failed to save {name}: {exc}") from exc
