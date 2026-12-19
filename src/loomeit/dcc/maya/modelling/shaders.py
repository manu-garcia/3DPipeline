"""Shader utilities (Layer 1 core).

Rules: explicit inputs, no selection queries, no dialogs. Errors are exceptions.
"""
from __future__ import annotations

from typing import Iterable, Sequence

from maya import cmds

from loomeit.core.exceptions import InvalidInputError, NodeNotFoundError
from loomeit.core.log import get_logger

log = get_logger(__name__)

DEFAULT_SHADING_GROUP = "initialShadingGroup"


def list_scene_meshes() -> list[str]:
    """Return long names of all non-intermediate mesh shapes in the scene."""
    return cmds.ls(type="mesh", long=True, noIntermediate=True) or []


def resolve_mesh_shapes(nodes: Iterable[str]) -> list[str]:
    """Resolve mesh shapes and/or transforms (including groups) to mesh shapes.

    Raises:
        NodeNotFoundError: a node does not exist.
        InvalidInputError: a node is neither a mesh nor a transform.
    """
    shapes: list[str] = []
    seen: set[str] = set()
    for node in nodes:
        if not isinstance(node, str):
            raise InvalidInputError(f"Expected node name (str), got {type(node).__name__}")
        if not cmds.objExists(node):
            raise NodeNotFoundError(f"Node does not exist: {node}")
        node_type = cmds.nodeType(node)
        if node_type == "mesh":
            found = cmds.ls(node, long=True) or [node]
        elif node_type == "transform":
            found = (
                cmds.listRelatives(
                    node, allDescendents=True, fullPath=True, type="mesh", noIntermediate=True
                )
                or []
            )
        else:
            raise InvalidInputError(f"Not a mesh or transform: {node} ({node_type})")
        for shape in found:
            if shape not in seen:
                seen.add(shape)
                shapes.append(shape)
    return shapes


def reset_shaders(
    meshes: Sequence[str] | str | None = None,
    shading_group: str = DEFAULT_SHADING_GROUP,
) -> list[str]:
    """Reassign meshes to the default shading group.

    Args:
        meshes: Mesh shapes/transforms to reset. ``None`` means *every mesh in the
            scene* (the headless default). An explicit empty sequence is a no-op.
        shading_group: Target shading group (defaults to ``initialShadingGroup``).

    Returns:
        Long names of the mesh shapes that were reassigned.
    """
    if meshes is None:
        shapes = list_scene_meshes()
    else:
        if isinstance(meshes, str):
            meshes = [meshes]
        shapes = resolve_mesh_shapes(meshes)

    if not shapes:
        log.info("reset_shaders: nothing to do")
        return []
    if not cmds.objExists(shading_group):
        raise NodeNotFoundError(f"Shading group does not exist: {shading_group}")

    cmds.sets(shapes, forceElement=shading_group)
    log.info("reset_shaders: reassigned %d mesh(es) to %s", len(shapes), shading_group)
    return shapes
