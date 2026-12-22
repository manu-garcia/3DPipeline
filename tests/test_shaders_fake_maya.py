"""Verifies Layer 1 logic without Maya by injecting a fake ``maya.cmds``."""
import importlib
import sys
import types

import pytest

from loomeit.core.exceptions import InvalidInputError, NodeNotFoundError

MODULE = "loomeit.dcc.maya.modelling.shaders"


class FakeCmds:
    def __init__(self):
        self.nodes = {
            "|cube": "transform",
            "|cube|cubeShape": "mesh",
            "|grp": "transform",
            "|grp|sphere": "transform",
            "|grp|sphere|sphereShape": "mesh",
            "|cam": "camera",
            "initialShadingGroup": "shadingEngine",
        }
        self.assigned = []

    def objExists(self, n):
        return n in self.nodes

    def nodeType(self, n):
        return self.nodes[n]

    def ls(self, *args, type=None, long=False, noIntermediate=False):
        if args:
            return [a for a in args if a in self.nodes]
        return sorted(n for n, t in self.nodes.items() if t == type)

    def listRelatives(self, node, allDescendents=False, fullPath=False, type=None, noIntermediate=False):
        return sorted(n for n, t in self.nodes.items() if n.startswith(node + "|") and t == type)

    def sets(self, members, forceElement=None):
        self.assigned.append((forceElement, list(members)))


@pytest.fixture
def shaders(monkeypatch):
    fake = FakeCmds()
    maya_pkg = types.ModuleType("maya")
    maya_pkg.cmds = fake
    monkeypatch.setitem(sys.modules, "maya", maya_pkg)
    monkeypatch.setitem(sys.modules, "maya.cmds", fake)
    sys.modules.pop(MODULE, None)
    module = importlib.import_module(MODULE)
    module._fake = fake
    yield module
    sys.modules.pop(MODULE, None)


def test_default_resets_all_scene_meshes(shaders):
    result = shaders.reset_shaders()
    assert result == ["|cube|cubeShape", "|grp|sphere|sphereShape"]
    assert shaders._fake.assigned == [("initialShadingGroup", result)]


def test_explicit_group_resolves_descendants(shaders):
    assert shaders.reset_shaders(["|grp"]) == ["|grp|sphere|sphereShape"]


def test_explicit_empty_list_is_noop(shaders):
    assert shaders.reset_shaders([]) == []
    assert shaders._fake.assigned == []


def test_missing_node_raises(shaders):
    with pytest.raises(NodeNotFoundError):
        shaders.reset_shaders(["|nope"])


def test_wrong_node_type_raises(shaders):
    with pytest.raises(InvalidInputError):
        shaders.reset_shaders(["|cam"])


def test_deduplicates(shaders):
    assert shaders.reset_shaders(["|cube", "|cube|cubeShape"]) == ["|cube|cubeShape"]
