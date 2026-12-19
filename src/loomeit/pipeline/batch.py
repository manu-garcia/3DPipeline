"""Batch runner: open each scene, run an operation, optionally save."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Iterable, Mapping

from loomeit.core.log import get_logger
from loomeit.dcc.base import Operation, SceneAdapter
from loomeit.pipeline.results import BatchReport, SceneResult

log = get_logger(__name__)


def run_batch(
    adapter: SceneAdapter,
    scenes: Iterable[Path],
    operation: Operation,
    *,
    operation_name: str = "operation",
    save: bool = False,
    options: Mapping[str, Any] | None = None,
    stop_on_error: bool = False,
) -> BatchReport:
    """Run ``operation`` on every scene using an already-entered ``adapter``."""
    report = BatchReport(operation=operation_name)
    options = dict(options or {})
    for scene in scenes:
        scene = Path(scene)
        start = time.perf_counter()
        try:
            log.info("Opening %s", scene)
            adapter.open_scene(scene)
            detail = operation(**options)
            if save:
                adapter.save_scene()
            result = SceneResult(str(scene), "ok", detail=detail, saved=save)
        except Exception as exc:
            log.exception("Failed on %s", scene)
            result = SceneResult(str(scene), "failed", error=f"{type(exc).__name__}: {exc}")
        result.duration_s = round(time.perf_counter() - start, 4)
        report.results.append(result)
        if result.status == "failed" and stop_on_error:
            break
    return report
