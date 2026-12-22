"""Enforces the spec's architectural rules statically and at import time."""
import ast
import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
PKG = SRC / "loomeit"
UI_DIR = PKG / "dcc" / "maya" / "ui"

API1_MODULES = {"maya.OpenMaya", "maya.OpenMayaUI", "maya.OpenMayaAnim", "maya.OpenMayaRender", "maya.OpenMayaMPx"}
QT_ROOTS = {"PySide6", "PySide2", "shiboken6", "shiboken2", "PyQt5", "PyQt6"}
DIALOGS = {"confirmDialog", "fileDialog", "fileDialog2", "promptDialog", "layoutDialog"}


def _py_files():
    return [p for p in PKG.rglob("*.py")]


def _imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module
            for alias in node.names:
                yield f"{node.module}.{alias.name}"


def _in_ui(path: Path) -> bool:
    return UI_DIR in path.parents


def test_no_mel_and_no_api1_anywhere():
    for path in _py_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for name in _imports(tree):
            assert name != "maya.mel" and not name.startswith("maya.mel."), f"MEL import in {path}"
            assert name not in API1_MODULES, f"API 1.0 import {name} in {path}"


def test_qt_only_inside_ui_package():
    for path in _py_files():
        if _in_ui(path):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for name in _imports(tree):
            assert name.split(".")[0] not in QT_ROOTS, f"Qt import in {path}"
        # UI modules may only be imported lazily (inside functions) outside the UI package.
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for name in _imports(ast.Module(body=[node], type_ignores=[])):
                    assert not name.startswith("loomeit.dcc.maya.ui"), f"Eager UI import in {path}"


def test_core_has_no_selection_queries_or_dialogs():
    for path in _py_files():
        if _in_ui(path):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            fname = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            assert fname not in DIALOGS, f"Dialog call {fname} in {path}"
            if fname in {"ls", "selectedNodes"}:
                for kw in node.keywords:
                    assert kw.arg not in {"selection", "sl"}, f"Selection query in {path}"
            assert fname != "selectedNodes", f"Selection query in {path}"


def test_top_level_init_is_lazy():
    code = (
        "import sys, loomeit, loomeit.dcc.maya, loomeit.dcc.maya.bootstrap;"
        "bad=[m for m in sys.modules if m.split('.')[0] in "
        "('PySide6','shiboken6','maya') or m.startswith('loomeit.dcc.maya.ui')];"
        "assert not bad, bad"
    )
    env = dict(os.environ, PYTHONPATH=str(SRC))
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
