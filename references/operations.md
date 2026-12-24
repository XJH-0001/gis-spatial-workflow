# Operations

## `reclassify`

Reclassify a continuous raster into classes `1..N` using ascending break values.

```json
{
  "id": "reclass",
  "op": "reclassify",
  "input": "slope1",
  "breaks": [0, 8, 15, 25, 35, 90],
  "output": "Reclass_slop2.tif"
}
```

- `breaks`: at least 2 ascending values. Class 1 = `[b0, b1)`, ..., last class includes the upper bound.
- Output: Int16 GeoTIFF, nodata `-9999`. Summary reports area per class.

## `raster_calc`

Evaluate an expression on a single raster. The variable `x` is the raster band.

```json
{
  "id": "le25",
  "op": "raster_calc",
  "input": "slope1",
  "expression": "x <= 25",
  "true_value": 1,
  "false_value": 0,
  "output": "Slope_le25.tif"
}
```

- Boolean expressions produce `true_value` / `false_value`.
- Numeric expressions (e.g. `"x * 0.01"`, `"(x > 10) & (x < 30)"`) produce the computed value.
- Output: Float32 GeoTIFF, nodata `-9999`.

## `tabulate_area`

Cross-tabulate two categorical rasters: zones × classes.

```json
{
  "id": "tab",
  "op": "tabulate_area",
  "zones": "landuse92",
  "classes": "Reclass_slop2.tif",
  "output": "面积制表.xlsx"
}
```

- `classes` is resampled to the `zones` grid by nearest neighbour when grids differ.
- Excel contains `交叉面积` and `交叉像元数` sheets.
- Summary reports total area (in square map units, plus km² if pixel units are metres).

## `zonal_stats`

Compute statistics of a value raster inside zones defined by another raster.

```json
{
  "id": "zonal",
  "op": "zonal_stats",
  "zones": "r5yield",
  "value": "organic",
  "stats": ["mean", "std", "min", "max"],
  "output": "分区统计.xlsx"
}
```

- Supported stats: `mean`, `std`, `min`, `max`, `median`, `count`.
- `value` is resampled to the `zones` grid when needed.

## `buffer`

Filter vector features, buffer by a fixed distance and dissolve.

```json
{
  "id": "buf",
  "op": "buffer",
  "input": "AIOStreets.shp",
  "filter": {"field": "STR_NAME", "value": "CYPRESS"},
  "distance": 50,
  "dissolve": true,
  "output": "CYPRESS_50m.gpkg"
}
```

- `filter` is optional: `field`, `value` (equality) or `values` (list) and `op` (`==`, `!=`, `in`).
- `distance` is in the layer CRS units; a projected CRS is strongly recommended.
- Output: GeoPackage with a single dissolved polygon when `dissolve` is true.

## `spatial_query`

Select features from an input layer that intersect another layer.

```json
{
  "id": "query",
  "op": "spatial_query",
  "input": "AIOZonecov.shp",
  "intersect_with": "CYPRESS_50m.gpkg",
  "output": "相交地块.gpkg"
}
```

- Output: GeoPackage of matching features.
- Summary reports feature count and total intersection area.

## `distance`

Euclidean distance raster from vector features to the full extent/resolution of a template raster.

```json
{
  "id": "dist",
  "op": "distance",
  "input": "point.shp",
  "template": "landuse.tif",
  "output": "dist_point.tif"
}
```

- Features are rasterized to the template grid (`all_touched=true`), then `scipy.ndimage.distance_transform_edt` is applied with pixel size sampling.
- Distance units are map units (metres for projected CRS).
- Output: Float32 GeoTIFF, nodata `-9999`.

## `slope_aspect`

Compute slope (degrees) and aspect (degrees, 0–360, flat = -1) from a DEM.

```json
{
  "id": "terrain",
  "op": "slope_aspect",
  "input": "dem.tif",
  "output_slope": "slope.tif",
  "output_aspect": "aspect.tif"
}
```

- Uses Horn's 3×3 method with the DEM pixel size.
- Output: two Float32 GeoTIFFs, nodata `-9999`.
- Summary reports slope min/max/mean and aspect min/max.
