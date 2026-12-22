from pathlib import Path

from loomeit.pipeline.batch import run_batch
from loomeit.pipeline.cli import main
from loomeit.pipeline.discovery import find_scenes


class FakeAdapter:
    def __init__(self):
        self.opened, self.saved = [], 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return None

    def open_scene(self, path):
        self.opened.append(Path(path))

    def save_scene(self):
        self.saved += 1


def _make_tree(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "backup").mkdir()
    for rel in ("x.ma", "a/y.mb", "a/z.txt", "backup/old.ma"):
        (tmp_path / rel).write_text("")
    return tmp_path


def test_find_scenes_filters_and_excludes(tmp_path):
    scenes = find_scenes(_make_tree(tmp_path))
    assert sorted(p.name for p in scenes) == ["x.ma", "y.mb"]


def test_find_scenes_non_recursive(tmp_path):
    assert [p.name for p in find_scenes(_make_tree(tmp_path), recursive=False)] == ["x.ma"]


def test_run_batch_reports_success_and_failure():
    adapter = FakeAdapter()

    def op(**_):
        if adapter.opened[-1].name == "bad.ma":
            raise RuntimeError("boom")
        return {"ok": True}

    report = run_batch(adapter, [Path("good.ma"), Path("bad.ma")], op, save=True, operation_name="t")
    assert (report.succeeded, report.failed, report.success) == (1, 1, False)
    assert adapter.saved == 1
    assert "RuntimeError" in report.results[1].error


def test_run_batch_stop_on_error():
    def op(**_):
        raise ValueError("x")

    report = run_batch(FakeAdapter(), [Path("a.ma"), Path("b.ma")], op, stop_on_error=True)
    assert len(report.results) == 1


def test_cli_dry_run_needs_no_dcc(tmp_path, capsys):
    root = _make_tree(tmp_path)
    assert main(["--root", str(root), "--operation", "reset_shaders", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "x.ma" in out and "old.ma" not in out
