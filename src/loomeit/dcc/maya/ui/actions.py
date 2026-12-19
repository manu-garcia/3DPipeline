"""UI actions: gather user intent, then pass explicit arguments to Layer 1."""
from __future__ import annotations

from maya import cmds

from loomeit.core.exceptions import LoomeitError
from loomeit.core.log import get_logger
from loomeit.dcc.maya.modelling import shaders

log = get_logger(__name__)


def _notify(message: str) -> None:
    cmds.inViewMessage(amg=f"Loomeit: {message}", pos="midCenter", fade=True)


def reset_shaders_all() -> None:
    try:
        reset = shaders.reset_shaders()  # None -> all meshes
    except LoomeitError as exc:
        cmds.warning(f"Loomeit: {exc}")
        return
    _notify(f"Reset shaders on {len(reset)} mesh(es)")


def reset_shaders_selected() -> None:
    selection = cmds.ls(selection=True, long=True) or []  # selection lives in UI only
    if not selection:
        cmds.warning("Loomeit: nothing selected")
        return
    try:
        reset = shaders.reset_shaders(selection)
    except LoomeitError as exc:
        cmds.warning(f"Loomeit: {exc}")
        return
    _notify(f"Reset shaders on {len(reset)} selected mesh(es)")


def reload_loomeit() -> None:
    """Reload all loomeit modules, then rebuild the UI on the next idle."""
    from maya import utils

    from loomeit.dev import reload as dev_reload

    reloaded = dev_reload.reload_package("loomeit")
    log.info("Reloaded %d module(s)", len(reloaded))
    utils.executeDeferred(_rebuild)


def _rebuild() -> None:
    from loomeit.dcc.maya import bootstrap

    bootstrap.rebuild_ui()
