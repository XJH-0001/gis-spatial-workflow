# Config Schema

A workflow config is a JSON object:

```json
{
  "name": "workflow_name",
  "data_dir": "D:/data/input",
  "output_dir": "D:/data/output",
  "steps": [ { "id": "step1", "op": "reclassify", "...": "..." } ]
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `name` | string | no | Workflow name written to summary |
| `data_dir` | string | yes | Base directory for relative input paths |
| `output_dir` | string | yes | Directory for all outputs and logs (created if missing) |
| `steps` | array | yes | Ordered list of operation objects |

## Path resolution

1. Absolute paths are used as-is.
2. For inputs: try `output_dir` first (to reference a previous step's output), then `data_dir`.
3. For outputs: resolved relative to `output_dir`.

## Common step fields

| Field | Type | Description |
|---|---|---|
| `id` | string | Unique step identifier (used in logs/summary) |
| `op` | string | Operation name, see `operations.md` |

## Supported `op` values

`reclassify`, `raster_calc`, `tabulate_area`, `zonal_stats`, `buffer`, `spatial_query`, `distance`, `slope_aspect`

Per-operation fields are documented in [operations.md](operations.md).

## Example

See `examples/ex4_spatial_analysis.json` and `examples/ex6_terrain.json`.

## Outputs

The runner always writes:

- `<output_dir>/结果摘要.json` — per-step metrics and `status`
- `<output_dir>/运行日志.txt` — same text printed to stdout
