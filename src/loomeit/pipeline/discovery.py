"""Scene file discovery (pure file-system logic)."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

DEFAULT_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "maya": (".ma", ".mb"),
    "blender": (".blend",),
    "unreal": (".umap", ".uasset"),
    "substance": (".sbs", ".spp"),
    "nuke": (".nk",),
}

DEFAULT_EXCLUDED_DIRS = frozenset({".git", "__pycache__", "backup", ".mayaSwatches"})


def find_scenes(
    root: str | Path,
    extensions: Iterable[str] = (".ma", ".mb"),
    recursive: bool = True,
    exclude_dirs: Iterable[str] = DEFAULT_EXCLUDED_DIRS,
) -> list[Path]:
    """Return sorted scene paths under ``root`` matching ``extensions``."""
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")
    exts = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
    excluded = set(exclude_dirs)
    iterator = root.rglob("*") if recursive else root.glob("*")
    found = [
        p
        for p in iterator
        if p.is_file()
        and p.suffix.lower() in exts
        and not any(part in excluded for part in p.relative_to(root).parts[:-1])
    ]
    return sorted(found)
