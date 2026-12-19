# loomeit (LMT)

Studio-grade, **headless-first** Python pipeline framework for DCC automation.
Primary target: **Autodesk Maya 2027** (Blender, Unreal, Substance, Nuke planned).
One codebase: the same logic runs from a Maya button, a `mayapy` farm worker or CI.

## Layers

| Layer | Package | Responsibility |
|---|---|---|
| 1 Core | `loomeit.dcc.maya.modelling` (and other domains) | Atomic, deterministic operations. Explicit inputs only; no selection queries, no dialogs; errors are exceptions. |
| 2 Pipeline | `loomeit.pipeline` | File discovery, headless open/save, batch loops, reports. Calls Layer 1. |
| 3 UI | `loomeit.dcc.maya.ui` | Menu/shelf. Gathers selection/intent and passes explicit arguments down. Only place Qt is imported. |

Rules enforced by `tests/test_architecture.py`: no MEL, no legacy `maya.OpenMaya*` (API 1.0),
no Qt outside `ui`, no eager UI imports, no dialogs/selection queries outside `ui`,
and importing `loomeit` / `loomeit.dcc.maya` / `bootstrap` pulls in no Maya or Qt modules.

## Layout

```
src/loomeit/
  core/            exceptions, logging
  dev/reload.py    dependency-ordered importlib.reload
  dcc/base.py      SceneAdapter protocol (DCC-neutral)
  dcc/maya/
    bootstrap.py   generic startup logic (called by userSetup.py)
    session.py     mayapy session (maya.standalone)
    operations.py  named operations for the batch runner
    modelling/shaders.py   MVP: reset_shaders()
    validation/ optimization/ assembly/   roadmap domains
    ui/            qt.py, menu.py, actions.py, shelf_builder.py
  dcc/{blender,unreal,substance,nuke}/    future adapters
  pipeline/        discovery, batch, registry, results, cli
scripts/userSetup.py   thin Maya entry point
loomeit.mod            Maya module file
```

## Install in Maya 2027

1. Copy this folder somewhere permanent (e.g. `D:/pipeline/loomeit`).
2. Add its path to `MAYA_MODULE_PATH` (the `loomeit.mod` file sits at the folder root), e.g. in `Maya.env`:
   `MAYA_MODULE_PATH = D:/pipeline/loomeit`
    - Open File Explorer and navigate to your Maya 2027 preferences folder:
      C:\Users\<YourUsername>\Documents\maya\2027\
      (Note: If you haven't launched Maya 2027 at least once yet, this folder won't exist until you open and close Maya).
3. Launch Maya. A **Loomeit** menu appears next to the native menus with:
   - Reset Shaders - All Meshes
   - Reset Shaders - Selected Meshes
   - Reload Loomeit (developer hot-reload)

Optional shelf: set `LOOMEIT_ENABLE_SHELF=1` before launching to also build the Loomeit shelf.

## Use from code

```python
from loomeit.dcc.maya.modelling import shaders

shaders.reset_shaders()                       # every mesh in the scene (headless default)
shaders.reset_shaders(["|pCube1", "|grp"])    # explicit meshes/transforms/groups
shaders.reset_shaders([])                     # explicit empty list: no-op
```

## Headless / batch

```bash
mayapy -m loomeit.pipeline.cli --root /studio/assets --operation reset_shaders --save --report report.json
# list the scenes that would be processed (no Maya needed):
python -m loomeit.pipeline.cli --root /studio/assets --operation reset_shaders --dry-run
```

Exit code is non-zero if any scene failed. Install with `pip install -e .[dev]` to get the
`loomeit-batch` command.

## Tests

```bash
pip install -e .[dev]
pytest                     # pure-Python tests (fake maya.cmds, architecture rules)
mayapy -m pytest tests/maya   # integration tests (need Maya 2027)
```

## Adding a new operation

1. Implement Layer 1 logic in a domain module (explicit inputs, returns data).
2. Register a batch wrapper in `dcc/maya/operations.py` (`OPERATIONS`).
3. Add a UI action in `ui/actions.py` and a menu item in `ui/menu.py`.

## Adding a new DCC

Create `loomeit/dcc/<name>/` with `session.py` (a `SceneAdapter`), `operations.py`
(`OPERATIONS`) and a bootstrap; register the session in `pipeline/registry.py`.
No core conventions change.

## Notes / limitations

- Hot reload infers dependencies from module namespaces; modules that only import
  dependencies inside functions are reloaded in alphabetical order relative to others.
- Written against Maya 2027 / PySide6; the Maya integration test and UI were not run
  inside Maya in the authoring environment.
