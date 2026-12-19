"""Dependency-ordered hot reloading for live development inside a DCC session."""
from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import Mapping

from loomeit.core.log import get_logger

log = get_logger(__name__)

_SELF = __name__


def _module_dependencies(module: ModuleType, prefix: str, available: Mapping[str, ModuleType]) -> set[str]:
    """Infer which package modules ``module`` depends on from its namespace."""
    deps: set[str] = set()
    for value in list(vars(module).values()):
        if isinstance(value, ModuleType):
            name = value.__name__
        else:
            name = getattr(value, "__module__", None)
        if (
            isinstance(name, str)
            and name != module.__name__
            and (name == prefix or name.startswith(prefix + "."))
            and name in available
        ):
            deps.add(name)
    return deps


def compute_reload_order(package: str = "loomeit", modules: Mapping[str, ModuleType] | None = None) -> list[str]:
    """Return loaded module names of ``package`` with dependencies before dependents."""
    modules = sys.modules if modules is None else modules
    names = sorted(
        n for n, m in modules.items() if m is not None and (n == package or n.startswith(package + "."))
    )
    available = {n: modules[n] for n in names}
    order: list[str] = []
    done: set[str] = set()
    visiting: set[str] = set()

    def visit(name: str) -> None:
        if name in done or name in visiting:  # cycles: first-seen wins
            return
        visiting.add(name)
        for dep in sorted(_module_dependencies(available[name], package, available)):
            visit(dep)
        visiting.discard(name)
        done.add(name)
        order.append(name)

    for name in names:
        visit(name)
    return order


def reload_package(package: str = "loomeit") -> list[str]:
    """Reload every loaded module of ``package`` in dependency order.

    This module is skipped so the running reloader is not replaced mid-call.
    """
    reloaded: list[str] = []
    for name in compute_reload_order(package):
        if name == _SELF:
            continue
        module = sys.modules.get(name)
        if module is None:
            continue
        try:
            importlib.reload(module)
            reloaded.append(name)
        except Exception:
            log.exception("Failed to reload %s", name)
    return reloaded
