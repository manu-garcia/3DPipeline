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

### Finding `mayapy` & Adding it to Windows `PATH`

Maya's Python interpreter (`mayapy.exe`) is not added to the Windows `PATH` during installation. You can either call it using its full path or add Maya's `bin` folder to your environment variables.

#### 1. Find your `mayapy.exe` path
By default on Windows, `mayapy.exe` is located inside your Maya installation's `bin` directory:

```text
C:\Program Files\Autodesk\Maya2027\bin\mayapy.exe
```

You can quickly locate all installed versions on your machine by running this command in **PowerShell**:

```powershell
Get-ChildItem "C:\Program Files\Autodesk\Maya*\bin\mayapy.exe"
```

#### 2. Option A: Add `mayapy` to your User `PATH` (Recommended for single-Maya setups)
1. Press the **Windows Key**, search for **`env`**, and select **"Edit environment variables for your account"**.
2. Under **User variables**, select **`Path`** and click **Edit...**
3. Click **New** and paste the path to your Maya `bin` folder (for example, `C:\Program Files\Autodesk\Maya2027\bin`).
4. Click **OK** to save and **restart your terminal** so the new `PATH` takes effect.

You can now run `mayapy` directly from any terminal:

Get the current Maya version
```powershell
mayapy -c "import maya.standalone, maya.cmds as cmds; maya.standalone.initialize(); print(cmds.about(version=True))"
```

#### 3. Option B: Session Alias (Recommended if you use multiple Maya versions)
If you switch between different Maya versions, avoid hardcoding one in your global `PATH` and instead create a temporary alias in your PowerShell session:

```powershell
Set-Alias mayapy "C:\Program Files\Autodesk\Maya2027\bin\mayapy.exe"
```
### Running `pytest` (Or other modules) with `mayapy`

`mayapy` uses its own isolated Python environment and **will not** automatically detect packages (like `pytest`) installed inside your local `.venv`. To run `tests/maya`, choose one of the following options:

* **Option 1: Install `pytest` directly into `mayapy`**
  ```powershell
  mayapy -m pip install pytest
  mayapy -m pytest tests/maya_integration -rs
  ```

* **Option 2: Reuse `.venv` packages temporarily via `PYTHONPATH` (Preferred for a quick test)**
  ```powershell
  \$env:PYTHONPATH = ".venv\Lib\site-packages"
  mayapy -m pytest tests/maya_integration -rs
  ```

## Setup (Optional — for CLI & Testing)

`loomeit` requires **zero installation** when imported inside Maya or run via `mayapy` (just ensure `src/` is on your `PYTHONPATH`, as explained above).

To run pure-Python tests (`pytest`), linting (`ruff`), or the standalone `loomeit-batch` CLI outside of Maya without polluting your system Python, install [uv](https://astral.sh):

https://docs.astral.sh/uv/getting-started/installation/#installation-methods

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Once `uv` is installed, sync the project's isolated `.venv` and dev tools:

```bash
uv sync --all-extras
```

## Headless / batch

```bash
# Process and save scenes (requires Maya's Python interpreter):
mayapy -m loomeit.pipeline.cli --root /studio/assets --operation reset_shaders --save --report report.json

# List scenes that would be processed (no Maya needed):
uv run loomeit-batch --root /studio/assets --operation reset_shaders --dry-run
```

## Tests

```bash
# Pure-Python unit tests (fake maya.cmds, architecture rules):
uv run pytest

# Integration tests (requires Maya 2027):
mayapy -m pytest tests/maya_integration -rs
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
