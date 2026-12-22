import json
import os
from pathlib import Path

import pytest

from loomeit import cli
from loomeit.pipeline import converters
from loomeit.pipeline.config import parse_config
from loomeit.pipeline.planner import JobStatus, plan_run, plan_task
from loomeit.pipeline.runner import PipelineError, run_pipeline


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch):
    monkeypatch.setattr(converters, "_REGISTRY", {})


def make_config(root, **over):
    t1 = {"name": "to usd", "action": "convert", "output_dir": "usd",
          "input_extensions": ["ma", "mb"], "output_extension": "usd", "recursive": True,
          "options": {"flag": True}}
    t2 = {"name": "to blend", "action": "convert", "input_dir": "usd", "output_dir": "blender",
          "input_extensions": ["usd"], "output_extension": "blend", "recursive": True}
    raw = {"run": {"name": "test-run"}, "project": {"root_dir": str(root)}, "tasks": [t1, t2]}
    raw.update(over)
    return parse_config(raw)


@pytest.fixture
def root(tmp_path):
    for rel in ("master/a.ma", "master/sub/b.MB", "master/ignore.txt", "master/backup/old.ma"):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("src")
    return tmp_path


def register_copy(calls=None, fail_on=None):
    def convert(src, dst, options):
        if calls is not None:
            calls.append((src.name, dst.name, dict(options)))
        if fail_on and src.name == fail_on:
            dst.write_text("partial")
            raise RuntimeError("boom")
        dst.write_text("out")

    for pair in [("ma", "usd"), ("mb", "usd"), ("usd", "blend")]:
        converters.register_converter(*pair)(convert)


# ---------------------------------------------------------------- planner
def test_plan_maps_paths_and_filters(root):
    cfg = make_config(root)
    plan = plan_task(cfg.tasks[0], root)
    got = sorted(j.destination.relative_to(root).as_posix() for j in plan.jobs)
    assert got == ["usd/a.usd", "usd/sub/b.usd"]  # backup/ and .txt excluded, .MB matched


def test_non_recursive_only_top_level(root):
    cfg = make_config(root)
    task = parse_config({**{"run": {"name": "r"}, "project": {"root_dir": str(root)}},
                         "tasks": [{"name": "x", "action": "convert", "output_dir": "o",
                                    "input_extensions": ["ma", "mb"], "output_extension": "usd"}]}).tasks[0]
    assert [j.source.name for j in plan_task(task, root).jobs] == ["a.ma"]


def test_dry_run_chains_outputs_of_earlier_tasks(root):
    plan = plan_run(make_config(root))
    second = plan.tasks[1]
    assert not (root / "usd").exists()
    assert sorted(j.destination.relative_to(root).as_posix() for j in second.jobs) == [
        "blender/a.blend", "blender/sub/b.blend"]
    assert all(j.source_is_planned for j in second.jobs)


def test_collision_detected(root):
    (root / "master" / "a.mb").write_text("x")  # a.ma and a.mb -> a.usd
    plan = plan_run(make_config(root))
    assert any("collision" in p for p in plan.problems)


def test_missing_root_and_converters_reported(tmp_path):
    plan = plan_run(make_config(tmp_path / "nope"))
    assert any("root_dir" in p for p in plan.problems)
    assert any("no converter" in p for p in plan.problems)


def test_up_to_date_skip_and_force(root):
    register_copy()
    cfg = make_config(root)
    run_pipeline(cfg)
    again = plan_task(cfg.tasks[0], root)
    assert {j.status for j in again.jobs} == {JobStatus.SKIP_UP_TO_DATE}
    forced = plan_task(cfg.tasks[0], root, force=True)
    assert {j.status for j in forced.jobs} == {JobStatus.CONVERT}
    src = root / "master" / "a.ma"  # touch source newer than output
    os.utime(src, (src.stat().st_atime, src.stat().st_mtime + 100))
    assert JobStatus.CONVERT in {j.status for j in plan_task(cfg.tasks[0], root).jobs}


# ---------------------------------------------------------------- runner
def test_full_run_chains_real_files(root):
    calls = []
    register_copy(calls)
    result = run_pipeline(make_config(root))
    assert result.success
    assert (root / "usd/a.usd").is_file() and (root / "blender/sub/b.blend").is_file()
    assert calls[0][2] == {"flag": True}  # options reach the converter
    assert not list(root.rglob("*.partial.*"))


def test_preflight_missing_converter_touches_nothing(root):
    with pytest.raises(PipelineError, match="no converter"):
        run_pipeline(make_config(root))
    assert not (root / "usd").exists()


def test_failure_cleans_partial_and_stops(root):
    register_copy(fail_on="a.ma")
    result = run_pipeline(make_config(root))
    assert not result.success
    assert result.not_run == ["to blend"]
    assert not (root / "usd/a.usd").exists()
    assert not list(root.rglob("*.partial.*"))
    assert (root / "usd/sub/b.usd").is_file()  # other files in the task still processed


def test_keep_going_runs_later_tasks(root):
    register_copy(fail_on="a.ma")
    result = run_pipeline(make_config(root), keep_going=True)
    assert result.not_run == [] and len(result.tasks) == 2 and not result.success


# ---------------------------------------------------------------- cli
def write_toml(root, tmp_path):
    p = tmp_path / "p.toml"
    p.write_text(f'''[run]
name = "cli-run"
[project]
root_dir = "{root.as_posix()}"
[[tasks]]
name = "t"
action = "convert"
output_dir = "usd"
input_extensions = ["ma"]
output_extension = "usd"
''')
    return p


def test_cli_dry_run_ok_with_converters(root, tmp_path, capsys):
    register_copy()
    cfg = write_toml(root, tmp_path)
    report = tmp_path / "plan.json"
    assert cli.main(["run", "-c", str(cfg), "--dry-run", "--report", str(report)]) == 0
    out = capsys.readouterr().out
    assert "cli-run" in out and "DRY RUN" in out and "master/a.ma -> usd/a.usd" in out
    assert not (root / "usd").exists()
    assert json.loads(report.read_text())["ok"] is True


def test_cli_dry_run_fails_without_converters(root, tmp_path, capsys):
    assert cli.main(["run", "-c", str(write_toml(root, tmp_path)), "-n"]) == 1
    assert "no converter registered" in capsys.readouterr().out


def test_cli_real_run_and_report(root, tmp_path):
    register_copy()
    report = tmp_path / "r.json"
    assert cli.main(["run", "-c", str(write_toml(root, tmp_path)), "--report", str(report)]) == 0
    assert (root / "usd/a.usd").is_file()
    assert json.loads(report.read_text())["tasks"][0]["converted"] == 1


def test_cli_config_error_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.toml"
    bad.write_text("[run]\n")
    assert cli.main(["run", "-c", str(bad)]) == 2
    assert "Invalid pipeline config" in capsys.readouterr().err
    assert cli.main(["run", "-c", str(tmp_path / "missing.toml")]) == 2


def test_cli_root_dir_override(root, tmp_path, capsys):
    register_copy()
    cfg = write_toml(tmp_path / "elsewhere", tmp_path)
    assert cli.main(["run", "-c", str(cfg), "-n", "--root-dir", str(root)]) == 0
