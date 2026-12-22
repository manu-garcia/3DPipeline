# Pipeline Configuration Specification (TOML)

Schema for configuring sequential asset-processing tasks.

**Source of truth:** the frozen dataclasses in `src/loomeit/pipeline/config.py`
(`RunConfig`, `ProjectConfig`, `TaskConfig`, `PipelineConfig`). This document must
list every field of those classes; `tests/test_config_docs.py` fails if they drift.
Unknown keys are rejected (with a "did you mean" hint), and all problems in a file
are reported together.

## `[run]`
Identity of this run.

| Field | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `name` | `string` | **Yes** | - | Label for this run, shown in CLI output and written to reports. |

## `[project]`
Global project settings applied across all tasks.

| Field | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `root_dir` | `string` | **Yes** | - | Base directory containing the asset sub-folders. A relative path is resolved against the folder containing the config file. |

## `[[tasks]]`
Ordered array of steps, executed top to bottom. A later task may read what an
earlier task produces (a dry run simulates this).

| Field | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `name` | `string` | **Yes** | - | Human-readable label; must be unique in the file. |
| `action` | `string` | **Yes** | - | Operation to execute. Currently: `"convert"`. |
| `input_dir` | `string` | No | `"master"` | Source sub-folder relative to `root_dir`. |
| `output_dir` | `string` | **Yes** | - | Destination sub-folder relative to `root_dir`. |
| `input_extensions` | `array[string]` | **Yes** | - | Extensions to match, no leading dot or wildcard (e.g. `["ma", "mb"]`). Matched case-insensitively. |
| `output_extension` | `string` | **Yes** | - | Extension of generated files, no leading dot (e.g. `"usd"`). |
| `recursive` | `boolean` | No | `false` | Scan nested sub-directories of `input_dir`. |
| `options` | `table` | No | `{}` | Free-form parameters for the action; written as `[tasks.options]`. |

### Validation rules
- `input_dir` / `output_dir` must be relative, must not contain `..`, and must name a sub-folder.
- Output files mirror the input's relative path with the new extension
  (`master/props/a.ma` -> `usd/props/a.usd`). Two inputs mapping to the same output is an error.
- If `output_extension` is also an input extension, `output_dir` must not be re-scanned as input.

## Complete example
See `examples/pipeline.toml`.
