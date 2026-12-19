"""loomeit (LMT): headless-first, multi-DCC pipeline framework.

This top-level package must stay import-light: it must never import Qt
bindings, ``loomeit.dcc.maya.ui`` or any DCC module.
"""

__version__ = "0.1.0"
__all__ = ["__version__"]
