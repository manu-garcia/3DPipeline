import sys
import types

from loomeit.dev.reload import compute_reload_order


def test_dependencies_come_first(monkeypatch):
    a = types.ModuleType("fakepkg.a")
    b = types.ModuleType("fakepkg.b")
    c = types.ModuleType("fakepkg.c")
    a.b = b          # a depends on b
    b.c = c          # b depends on c
    pkg = types.ModuleType("fakepkg")
    pkg.a = a
    for mod in (pkg, a, b, c):
        monkeypatch.setitem(sys.modules, mod.__name__, mod)
    order = compute_reload_order("fakepkg")
    assert order.index("fakepkg.c") < order.index("fakepkg.b") < order.index("fakepkg.a")
    assert order.index("fakepkg.a") < order.index("fakepkg")


def test_cycles_do_not_hang(monkeypatch):
    x = types.ModuleType("cyc.x")
    y = types.ModuleType("cyc.y")
    x.y = y
    y.x = x
    for mod in (x, y):
        monkeypatch.setitem(sys.modules, mod.__name__, mod)
    assert set(compute_reload_order("cyc")) == {"cyc.x", "cyc.y"}
