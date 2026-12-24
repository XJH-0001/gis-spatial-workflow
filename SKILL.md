---
name: gis-spatial-workflow
description: 配置驱动的 GIS 空间分析工作流。用 JSON 配置对本地栅格/矢量数据执行栅格重分类、栅格计算、面积制表、分区统计、矢量缓冲区、空间相交查询、欧氏距离制表和坡度/坡向计算，并输出 GeoTIFF、GPKG、Excel 与结果摘要。适合“空间分析基本操作”“缓冲区分析”“地形分析”等可复现的 GIS 分析任务。
---

# GIS Spatial Workflow

## When to use

Use this skill when a task can be expressed as a repeatable GIS analysis pipeline, for example:

- 栅格重分类、阈值提取、栅格计算
- 面积制表（Tabulate Area）、分区统计（Zonal Statistics）
- 矢量缓冲区、按位置选择/相交查询
- 欧氏距离制表、坡度/坡向计算
- 需要把一套空间分析流程交付为可复现脚本的场景

Do **not** use for pure map styling or GUI-only operations (digitizing, georeferencing dialogs).

## Requirements

Python 3.10+ with:

```bash
pip install numpy pandas rasterio geopandas shapely scipy openpyxl
```

- Vector buffer/distance requires a **projected CRS** (units in meters/feet); geographic coordinates will be processed in degrees and must be documented.
- Raster calculations are performed in the raster's own coordinate units and pixel grid.

## Workflow

1. **Inspect data** — confirm paths, CRS, resolution, attribute fields and valid ranges.
2. **Write a JSON config** — declare `data_dir`, `output_dir`, and an ordered `steps` list.
3. **Run the workflow** with `scripts/geo_workflow.py`.
4. **Verify outputs** — read `结果摘要.json` (`status` should be `success`), check log and generated files.

## Run

```bash
python scripts/geo_workflow.py --config examples/ex4_spatial_analysis.json
```

The script prints `[i/N]` logs, writes them to `运行日志.txt`, and writes `结果摘要.json` into `output_dir`.

## Config example

```json
{
  "name": "ex4_spatial_analysis",
  "data_dir": "D:/data/ex4/datax",
  "output_dir": "D:/output/ex4_workflow",
  "steps": [
    {"id": "reclass", "op": "reclassify", "input": "slope1", "breaks": [0, 8, 15, 25, 35, 90], "output": "Reclass_slop2.tif"},
    {"id": "le25", "op": "raster_calc", "input": "slope1", "expression": "x <= 25", "true_value": 1, "false_value": 0, "output": "Slope_le25.tif"},
    {"id": "tab", "op": "tabulate_area", "zones": "landuse92", "classes": "Reclass_slop2.tif", "output": "面积制表.xlsx"},
    {"id": "zonal", "op": "zonal_stats", "zones": "r5yield", "value": "organic", "stats": ["mean", "std", "min", "max"], "output": "分区统计.xlsx"},
    {"id": "buf", "op": "buffer", "input": "streets.shp", "filter": {"field": "STR_NAME", "value": "CYPRESS"}, "distance": 50, "dissolve": true, "output": "buffer.gpkg"},
    {"id": "query", "op": "spatial_query", "input": "parcels.shp", "intersect_with": "buffer.gpkg", "output": "selected.gpkg"}
  ]
}
```

Inputs can be absolute paths or names resolved against `data_dir`; step outputs can be referenced by filename in later steps. See `references/config_schema.md` and `references/operations.md` for all fields.

## Supported operations

| op | Purpose | Key parameters |
|---|---|---|
| `reclassify` | 按断点把连续栅格分为 1..N 级 | `input`, `breaks`, `output` |
| `raster_calc` | 用 `x` 表达式做阈值/算术运算 | `input`, `expression`, `true_value`, `false_value`, `output` |
| `tabulate_area` | 分区栅格 × 分类栅格的交叉面积表 | `zones`, `classes`, `output` |
| `zonal_stats` | 分区内数值栅格统计 | `zones`, `value`, `stats`, `output` |
| `buffer` | 矢量筛选后建立缓冲区并融合 | `input`, `filter`, `distance`, `dissolve`, `output` |
| `spatial_query` | 选出与另一图层相交的要素 | `input`, `intersect_with`, `output` |
| `distance` | 矢量源到全图的欧氏距离栅格 | `input`, `template`, `output` |
| `slope_aspect` | DEM 计算坡度、坡向 | `input`, `output_slope`, `output_aspect` |

## Output conventions

- Rasters: GeoTIFF, compressed, with nodata (`-9999` for float/int outputs; 255 for binary Byte outputs).
- Vectors: GeoPackage.
- Tables: Excel (`.xlsx`) with `面积`/`统计` sheets.
- Always returns `结果摘要.json` with per-step metrics and `"status": "success"` on completion.

## Quality checks

- Use `rasterio` metadata to confirm pixel size, CRS and nodata before analysis.
- For `tabulate_area`, if zone and class grids differ, the class raster is sampled to the zone grid by nearest neighbour; keep pixel sizes close.
- For `buffer`/`distance`, verify CRS is projected; otherwise distances are in degrees.
- For `raster_calc`, never pass untrusted expressions; the expression is evaluated with NumPy arrays only.

## References

- `references/config_schema.md` — config fields and validation rules
- `references/operations.md` — per-operation parameters and outputs
- `examples/ex4_spatial_analysis.json` — full Experiment 4 example
- `examples/ex6_terrain.json` — terrain/slope/aspect example
