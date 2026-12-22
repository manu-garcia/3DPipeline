"""Keeps docs/pipeline-config.md in sync with the config dataclasses."""
from dataclasses import fields
from pathlib import Path

import pytest

from loomeit.pipeline.config import PipelineConfig, ProjectConfig, RunConfig, TaskConfig

DOC = (Path(__file__).resolve().parents[1] / "docs" / "pipeline-config.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("cls", [RunConfig, ProjectConfig, TaskConfig])
def test_every_field_is_documented(cls):
    for f in fields(cls):
        assert f"`{f.name}`" in DOC, f"{cls.__name__}.{f.name} missing from docs/pipeline-config.md"


def test_every_table_is_documented():
    for f in fields(PipelineConfig):
        assert f"`[{f.name}]`" in DOC or f"`[[{f.name}]]`" in DOC
