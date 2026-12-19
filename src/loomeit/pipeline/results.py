"""Structured batch results."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SceneResult:
    path: str
    status: str  # "ok" | "failed"
    detail: Any = None
    error: str | None = None
    duration_s: float = 0.0
    saved: bool = False


@dataclass
class BatchReport:
    operation: str
    results: list[SceneResult] = field(default_factory=list)

    @property
    def succeeded(self) -> int:
        return sum(1 for r in self.results if r.status == "ok")

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if r.status == "failed")

    @property
    def success(self) -> bool:
        return self.failed == 0

    def to_dict(self) -> dict:
        return {
            "operation": self.operation,
            "total": len(self.results),
            "succeeded": self.succeeded,
            "failed": self.failed,
            "results": [asdict(r) for r in self.results],
        }

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2, default=str), encoding="utf-8")
