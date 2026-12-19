"""Named operations the pipeline layer can run against an open scene."""
from __future__ import annotations

from typing import Any

from loomeit.dcc.maya.modelling import shaders


def reset_shaders(**_options: Any) -> dict:
    """Reset every mesh in the open scene to the default shading group."""
    return {"meshes_reset": len(shaders.reset_shaders())}


OPERATIONS = {
    "reset_shaders": reset_shaders,
}
