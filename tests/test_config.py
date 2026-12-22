from pathlib import Path

import pytest

from loomeit.pipeline.config import Action, ConfigError, load_config, parse_config

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "pipeline.toml"


def valid(**task_overrides):
    task = {
        "name": "t1", "action": "convert", "output_dir": "usd",
        "input_extensions": ["ma", "MB"], "output_extension": "usd",
    }
    task.update(task_overrides)
    return {"run": {"name": "r"}, "project": {"root_dir": "/p"}, "tasks": [task]}


def problems_of(raw):
    with pytest.raises(ConfigError) as exc:
        parse_config(raw)
    return exc.value.problems


def test_example_file_loads():
    cfg = load_config(EXAMPLE)
    assert cfg.run.name == "cyber_alley_nightly"
    assert cfg.project.root_dir == EXAMPLE.parent.resolve() / "assets"  # relative -> config dir
    assert [t.name for t in cfg.tasks][0] == "Convert Master Assets to USD"
    assert cfg.tasks[0].options["subdivision"] == "none"


def test_defaults_and_normalisation():
    task = parse_config(valid()).tasks[0]
    assert task.input_dir == Path("master")
    assert task.recursive is False
    assert task.input_extensions == ("ma", "mb")  # lower-cased
    assert task.action is Action.CONVERT
    assert dict(task.options) == {}


def test_models_are_immutable():
    cfg = parse_config(valid())
    with pytest.raises(Exception):
        cfg.run.name = "x"  # type: ignore[misc]
    with pytest.raises(TypeError):
        cfg.tasks[0].options["a"] = 1  # type: ignore[index]


def test_missing_sections_all_reported():
    msgs = problems_of({})
    assert any("[run]" in m for m in msgs)
    assert any("[project]" in m for m in msgs)
    assert any("tasks" in m for m in msgs)


def test_all_problems_collected_at_once():
    raw = valid(output_dir="/abs", input_extensions=[".ma"], output_extension="*.usd", recursive="yes", action="bake")
    msgs = problems_of(raw)
    for needle in ("output_dir", "input_extensions", "output_extension", "recursive", "action"):
        assert any(needle in m for m in msgs), needle


def test_unknown_key_gets_hint():
    msgs = problems_of(valid(outputdir="x"))
    assert any("did you mean 'output_dir'" in m for m in msgs)


@pytest.mark.parametrize("bad", ["../out", "a/../../b", "/abs", "C:\\x", ".", ""])
def test_bad_dirs_rejected(bad):
    assert problems_of(valid(output_dir=bad))


def test_backslash_dirs_are_normalised():
    assert parse_config(valid(output_dir="a\\b")).tasks[0].output_dir == Path("a/b")


def test_duplicate_task_names():
    raw = valid()
    raw["tasks"].append(dict(raw["tasks"][0], output_dir="other"))
    assert any("more than once" in m for m in problems_of(raw))


def test_output_rescanned_as_input_rejected():
    msgs = problems_of(valid(input_dir="a", output_dir="a", input_extensions=["usd"]))
    assert any("re-scanned" in m for m in msgs)
    nested = problems_of(valid(input_dir="a", output_dir="a/out", input_extensions=["usd"], recursive=True))
    assert any("re-scanned" in m for m in nested)
    # non-recursive nested output is fine
    parse_config(valid(input_dir="a", output_dir="a/out", input_extensions=["usd"]))


def test_options_must_be_table():
    assert any("options" in m for m in problems_of(valid(options=[1])))


def test_file_errors(tmp_path):
    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path / "missing.toml")
    bad = tmp_path / "bad.toml"
    bad.write_text("[run\nname=")
    with pytest.raises(ConfigError, match="syntax"):
        load_config(bad)
