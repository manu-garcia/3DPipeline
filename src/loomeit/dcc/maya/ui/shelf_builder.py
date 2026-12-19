"""Programmatic Loomeit shelf (exploration track). Buttons are thin wrappers."""
from __future__ import annotations

from maya import cmds

SHELF_NAME = "Loomeit"
SHELF_PARENT = "ShelfLayout"  # Maya's top-level shelf tab layout

#: Declarative, version-controlled button definitions.
BUTTONS = [
    {
        "label": "ResetAll",
        "annotation": "Reset shaders on all meshes",
        "command": "from loomeit.dcc.maya.ui import actions; actions.reset_shaders_all()",
    },
    {
        "label": "ResetSel",
        "annotation": "Reset shaders on selected meshes",
        "command": "from loomeit.dcc.maya.ui import actions; actions.reset_shaders_selected()",
    },
    {
        "label": "Reload",
        "annotation": "Reload loomeit modules",
        "command": "from loomeit.dcc.maya.ui import actions; actions.reload_loomeit()",
    },
]


def build_shelf() -> str:
    """Create or refresh the Loomeit shelf from ``BUTTONS``."""
    if cmds.shelfLayout(SHELF_NAME, exists=True):
        for child in cmds.shelfLayout(SHELF_NAME, query=True, childArray=True) or []:
            cmds.deleteUI(child)
    else:
        cmds.shelfLayout(SHELF_NAME, parent=SHELF_PARENT)

    for button in BUTTONS:
        cmds.shelfButton(
            parent=SHELF_NAME,
            label=button["label"],
            annotation=button["annotation"],
            imageOverlayLabel=button["label"],
            image1="commandButton.png",
            command=button["command"],
            sourceType="python",
        )
    return SHELF_NAME
