"""Lazy resolution of DCC adapters and operations (keeps DCC imports on demand)."""
from __future__ import annotations

import importlib

from loomeit.core.exceptions import DCCNotAvailableError, InvalidInputError
from loomeit.dcc.base import Operation, SceneAdapter

_SESSION_CLASSES = {"maya": ("loomeit.dcc.maya.session", "MayaSession")}


def supported_dccs() -> list[str]:
    return sorted(_SESSION_CLASSES)


def get_adapter(dcc: str) -> SceneAdapter:
    try:
        module_name, class_name = _SESSION_CLASSES[dcc]
    except KeyError:
        raise DCCNotAvailableError(
            f"No adapter for DCC '{dcc}'. Supported: {', '.join(supported_dccs())}"
        ) from None
    return getattr(importlib.import_module(module_name), class_name)()


def get_operations(dcc: str) -> dict[str, Operation]:
    try:
        module = importlib.import_module(f"loomeit.dcc.{dcc}.operations")
    except ImportError as exc:
        raise DCCNotAvailableError(f"No operations module for DCC '{dcc}'") from exc
    return dict(module.OPERATIONS)


def get_operation(dcc: str, name: str) -> Operation:
    operations = get_operations(dcc)
    if name not in operations:
        raise InvalidInputError(f"Unknown operation '{name}'. Available: {', '.join(sorted(operations))}")
    return operations[name]
