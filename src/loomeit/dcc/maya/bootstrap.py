"""Generic startup logic invoked by the thin ``userSetup.py``.

Importing this module is safe in any environment: Maya imports happen inside
functions and UI modules are only imported on demand in a GUI session.
"""
from __future__ import annotations

import os

from loomeit.core.log import get_logger

log = get_logger(__name__)

_initialized = False


def is_gui_session() -> bool:
    from maya import cmds

    return not cmds.about(batch=True)


def initialize() -> None:
    """Entry point called from ``userSetup.py``. Idempotent; a no-op when headless."""
    global _initialized
    if _initialized:
        return
    _initialized = True
    if not is_gui_session():
        log.info("Headless Maya session: UI not installed")
        return
    from maya import utils

    # Defer until Maya's main window and menu bar exist.
    utils.executeDeferred(install_ui)


def install_ui() -> None:
    """Build the Loomeit menu (and optionally the shelf). Lazy UI import."""
    from loomeit.dcc.maya.ui import menu

    menu.build_menu()
    if os.environ.get("LOOMEIT_ENABLE_SHELF") == "1":
        from loomeit.dcc.maya.ui import shelf_builder

        shelf_builder.build_shelf()


def rebuild_ui() -> None:
    """Rebuild UI after a module reload (used by the Reload action)."""
    install_ui()
