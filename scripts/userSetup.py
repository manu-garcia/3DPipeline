"""Thin Maya startup entry point.

All real startup logic lives in ``loomeit.dcc.maya.bootstrap``. Keep this file
free of logic so that the same pattern can be mirrored for other DCCs.
"""
import traceback

try:
    from loomeit.dcc.maya import bootstrap

    bootstrap.initialize()
except Exception:  # never block Maya from starting
    traceback.print_exc()
