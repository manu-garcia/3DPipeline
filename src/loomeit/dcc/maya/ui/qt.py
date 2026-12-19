"""Isolated Qt imports (PySide6 / shiboken6). Staged early to validate the environment."""
from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: F401
import shiboken6  # noqa: F401


def check_environment() -> dict:
    """Return Qt binding versions, proving the bindings import correctly."""
    return {
        "PySide6": getattr(QtCore, "__version__", "unknown"),
        "Qt": QtCore.qVersion(),
        "shiboken6": getattr(shiboken6, "__version__", "unknown"),
    }


def maya_main_window():
    """Return Maya's main window as a QWidget (without legacy OpenMayaUI API 1.0)."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        return None
    for widget in app.topLevelWidgets():
        if widget.objectName() == "MayaWindow":
            return widget
    return None
