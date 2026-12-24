# gis-spatial-workflow

A config-driven GIS spatial analysis Skill for AI agents. It packages common raster/vector spatial analysis operations into a reproducible JSON workflow, outputs GeoTIFF / GeoPackage / Excel results, and prints a step-by-step log plus a JSON summary.

## Features

- Raster reclassification (`reclassify`)
- Raster calculator (`raster_calc`)
- Tabulate area (`tabulate_area`)
- Zonal statistics (`zonal_stats`)
- Vector buffer with dissolve (`buffer`)
- Spatial query / intersect selection (`spatial_query`)
- Euclidean distance raster (`distance`)
- Slope and aspect from DEM (`slope_aspect`)

## Installation

```bash
pip install numpy pandas rasterio geopandas shapely scipy openpyxl
```

Copy the folder into your agent's skills directory:

- Project scope: `.opencode/skills/gis-spatial-workflow/`
- Global scope: `~/.config/opencode/skills/gis-spatial-workflow/`

## Usage

```bash
python scripts/geo_workflow.py --config examples/ex4_spatial_analysis.json
```

The workflow writes results to the `output_dir` declared in the config:

```text
output_dir/
├─ 结果摘要.json
├─ 运行日志.txt
├─ *.tif
├─ *.gpkg
└─ *.xlsx
```

## Repository layout

```text
gis-spatial-workflow/
├─ SKILL.md
├─ README.md
├─ scripts/
│  └─ geo_workflow.py
├─ references/
│  ├─ config_schema.md
│  └─ operations.md
└─ examples/
   ├─ ex4_spatial_analysis.json
   └─ ex6_terrain.json
```

## License

MIT
