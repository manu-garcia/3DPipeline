"""Top-level ``Loomeit`` menu (``LoomeitMenu``) parented to ``MayaWindow``."""
from __future__ import annotations

from maya import cmds

from loomeit.core.log import get_logger
from loomeit.dcc.maya.ui import qt

log = get_logger(__name__)

MENU_NAME = "LoomeitMenu"
MENU_LABEL = "Loomeit"
MAIN_WINDOW = "MayaWindow"


def _run(action_name: str):
    """Build a callback that resolves the action at call time (hot-reload friendly)."""

    def _callback(*_args):
        import importlib

        actions = importlib.import_module("loomeit.dcc.maya.ui.actions")
        getattr(actions, action_name)()

    return _callback


def build_menu() -> str:
    """(Re)create the Loomeit menu and return its name."""
    try:
        log.info("Qt environment: %s", qt.check_environment())
    except Exception as exc:  # report, but never block menu creation
        log.warning("Qt environment check failed: %s", exc)

    if cmds.menu(MENU_NAME, exists=True):
        cmds.deleteUI(MENU_NAME)

    cmds.menu(MENU_NAME, label=MENU_LABEL, parent=MAIN_WINDOW, tearOff=True)
    cmds.menuItem(label="Modelling", divider=True, dividerLabel="Modelling")
    cmds.menuItem(
        label="Reset Shaders - All Meshes",
        command=_run("reset_shaders_all"),
        annotation="Assign every mesh in the scene to initialShadingGroup",
    )
    cmds.menuItem(
        label="Reset Shaders - Selected Meshes",
        command=_run("reset_shaders_selected"),
        annotation="Assign the selected meshes to initialShadingGroup",
    )
    cmds.menuItem(divider=True, dividerLabel="Developer")
    cmds.menuItem(
        label="Reload Loomeit",
        command=_run("reload_loomeit"),
        annotation="Reload all loomeit modules in dependency order",
    )
    return MENU_NAME
