#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GIS Spatial Workflow — config-driven spatial analysis runner."""
import argparse
import json
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from scipy.ndimage import distance_transform_edt
import geopandas as gpd
from shapely.ops import unary_union


def read_raster(path):
    with rasterio.open(path) as d:
        arr = d.read(1).astype("float64")
        valid = np.isfinite(arr)
        if d.nodata is not None:
            valid &= arr != d.nodata
        prof = d.profile.copy()
        return arr, valid, prof, d.transform, d.crs, d.res


def write_raster(path, arr, valid, prof, dtype="float32", nodata=-9999.0):
    p = prof.copy()
    for k in ("blockxsize", "blockysize", "tiled", "interleave"):
        p.pop(k, None)
    p.update(driver="GTiff", dtype=dtype, count=1, nodata=nodata, compress="lzw")
    out = np.where(valid, arr, nodata)
    if dtype == "int16":
        out = out.astype("int16")
    elif dtype == "uint8":
        out = out.astype("uint8")
    else:
        out = out.astype("float32")
    with rasterio.open(path, "w", **p) as o:
        o.write(out, 1)


def align_to_grid(src_arr, src_valid, src_t, src_res, dst_t, dst_res, shape):
    """Sample src raster to dst grid using nearest neighbour by coordinates."""
    dx = dst_t.c + (np.arange(shape[1]) + 0.5) * dst_res[0]
    dy = dst_t.f - (np.arange(shape[0]) + 0.5) * dst_res[1]
    col = np.floor((dx - src_t.c) / src_res[0]).astype(int)
    row = np.floor((src_t.f - dy) / src_res[1]).astype(int)
    ok_c = (col >= 0) & (col < src_arr.shape[1])
    ok_r = (row >= 0) & (row < src_arr.shape[0])
    col_c = np.clip(col, 0, src_arr.shape[1] - 1)
    row_c = np.clip(row, 0, src_arr.shape[0] - 1)
    a = src_arr[row_c][:, col_c]
    v = src_valid[row_c][:, col_c] & ok_r[:, None] & ok_c[None, :]
    return a, v


class Runner:
    def __init__(self, config):
        self.cfg = config
        self.data_dir = config["data_dir"]
        self.output_dir = config["output_dir"]
        os.makedirs(self.output_dir, exist_ok=True)
        self.log_path = os.path.join(self.output_dir, "运行日志.txt")
        self._logf = open(self.log_path, "w", encoding="utf-8")
        self.results = {}
        self.t0 = time.time()

    def log(self, msg=""):
        print(msg)
        self._logf.write(str(msg) + "\n")
        self._logf.flush()

    def resolve_in(self, p):
        if os.path.isabs(p):
            return p
        for base in (self.output_dir, self.data_dir):
            c = os.path.join(base, p)
            if os.path.exists(c):
                return c
        return os.path.join(self.data_dir, p)

    def out(self, p):
        if os.path.isabs(p):
            return p
        return os.path.join(self.output_dir, p)

    # ---------------- operations ----------------
    def op_reclassify(self, st):
        src = self.resolve_in(st["input"])
        arr, valid, prof, tr, crs, res = read_raster(src)
        breaks = list(st["breaks"])
        if len(breaks) < 2:
            raise ValueError("reclassify requires at least 2 breaks")
        cls = np.full(arr.shape, -9999, dtype="int16")
        for i in range(len(breaks) - 1):
            lo, hi = breaks[i], breaks[i + 1]
            m = valid & (arr >= lo) & (arr <= hi if i == len(breaks) - 2 else arr < hi)
            cls[m] = i + 1
        out = self.out(st["output"])
        write_raster(out, cls, cls > 0, prof, "int16", -9999)
        px = abs(res[0] * res[1])
        counts = {str(i + 1): int((cls == i + 1).sum()) for i in range(len(breaks) - 1)}
        return {
            "output": out,
            "class_counts": counts,
            "class_area_km2": {k: round(v * px / 1e6, 3) for k, v in counts.items()},
        }

    def op_raster_calc(self, st):
        src = self.resolve_in(st["input"])
        arr, valid, prof, tr, crs, res = read_raster(src)
        expr = st["expression"]
        with np.errstate(all="ignore"):
            val = eval(expr, {"__builtins__": {}}, {"x": arr, "np": np})
        if isinstance(val, np.ndarray) and val.dtype == bool:
            out_arr = np.where(val, float(st.get("true_value", 1)), float(st.get("false_value", 0)))
        else:
            out_arr = np.asarray(val, dtype="float64")
        out = self.out(st["output"])
        write_raster(out, out_arr, valid, prof, "float32", -9999)
        return {
            "output": out,
            "expression": expr,
            "min": float(np.nanmin(out_arr[valid])) if valid.any() else None,
            "max": float(np.nanmax(out_arr[valid])) if valid.any() else None,
            "valid_cells": int(valid.sum()),
        }

    def op_tabulate_area(self, st):
        zarr, zvalid, zprof, zt, zcrs, zres = read_raster(self.resolve_in(st["zones"]))
        carr, cvalid, cprof, ct, ccrs, cres = read_raster(self.resolve_in(st["classes"]))
        if zarr.shape != carr.shape or zt != ct:
            c2, cv2 = align_to_grid(carr, cvalid, ct, cres, zt, zres, zarr.shape)
        else:
            c2, cv2 = carr, cvalid
        valid = zvalid & cv2
        classes = [int(v) for v in np.unique(c2[valid])]
        zones = [int(v) for v in np.unique(zarr[valid])]
        counts = pd.DataFrame(0, index=zones, columns=classes, dtype="int64")
        for zv in zones:
            for cv in classes:
                counts.loc[zv, cv] = int(((zarr == zv) & (c2 == cv) & valid).sum())
        px = abs(zres[0] * zres[1])
        area = counts * px / 1e6  # km2 if metres
        counts.columns = [f"类{c}" for c in classes]
        area.columns = [f"类{c}" for c in classes]
        out = self.out(st["output"])
        with pd.ExcelWriter(out, engine="openpyxl") as w:
            area.round(4).to_excel(w, sheet_name="交叉面积")
            counts.to_excel(w, sheet_name="交叉像元数")
        return {
            "output": out,
            "zones": len(zones),
            "classes": len(classes),
            "total_km2": round(float(area.values.sum()), 3) if px >= 1 else None,
            "total_pixel_area": float(counts.values.sum() * px),
        }

    def op_zonal_stats(self, st):
        zarr, zvalid, zprof, zt, zcrs, zres = read_raster(self.resolve_in(st["zones"]))
        varr, vvalid, vprof, vt, vcrs, vres = read_raster(self.resolve_in(st["value"]))
        if zarr.shape != varr.shape or zt != vt:
            v2, vv2 = align_to_grid(varr, vvalid, vt, vres, zt, zres, zarr.shape)
        else:
            v2, vv2 = varr, vvalid
        stats = st.get("stats", ["mean", "std", "min", "max"])
        rows = []
        for zv in [int(v) for v in np.unique(zarr[zvalid & vv2])]:
            vals = v2[(zarr == zv) & vv2 & zvalid]
            row = {"zone": zv, "count": int(vals.size)}
            if "mean" in stats: row["mean"] = round(float(vals.mean()), 4)
            if "std" in stats: row["std"] = round(float(vals.std(ddof=1)) if vals.size > 1 else 0.0, 4)
            if "min" in stats: row["min"] = round(float(vals.min()), 4)
            if "max" in stats: row["max"] = round(float(vals.max()), 4)
            if "median" in stats: row["median"] = round(float(np.median(vals)), 4)
            rows.append(row)
        out = self.out(st["output"])
        pd.DataFrame(rows).to_excel(out, index=False)
        return {"output": out, "zones": rows}

    def _filter(self, gdf, f):
        if not f:
            return gdf
        field = f["field"]
        op = f.get("op", "==")
        if op == "in":
            return gdf[gdf[field].isin(f.get("values", []))]
        val = f.get("value")
        return gdf[gdf[field] != val] if op == "!=" else gdf[gdf[field] == val]

    def op_buffer(self, st):
        gdf = gpd.read_file(self.resolve_in(st["input"]))
        n_in = len(gdf)
        gdf = self._filter(gdf, st.get("filter"))
        if len(gdf) == 0:
            raise ValueError("buffer filter matched 0 features")
        dist = float(st["distance"])
        geoms = gdf.geometry.buffer(dist)
        if st.get("dissolve", True):
            geom = unary_union(list(geoms))
            outgdf = gpd.GeoDataFrame({"name": [st.get("id", "buffer")]}, geometry=[geom], crs=gdf.crs)
        else:
            outgdf = gdf.copy()
            outgdf["geometry"] = geoms
        out = self.out(st["output"])
        outgdf.to_file(out, layer="buffer", driver="GPKG")
        return {
            "output": out,
            "features_in": n_in,
            "features_selected": int(len(gdf)),
            "features_out": int(len(outgdf)),
            "area": round(float(outgdf.geometry.area.sum()), 2),
            "crs_geographic": bool(gdf.crs.is_geographic),
        }

    def op_spatial_query(self, st):
        src = gpd.read_file(self.resolve_in(st["input"]))
        target = gpd.read_file(self.resolve_in(st["intersect_with"]))
        geom = unary_union(list(target.geometry))
        sel = src[src.intersects(geom)].copy()
        sel["intersect_area"] = sel.geometry.intersection(geom).area
        out = self.out(st["output"])
        sel.to_file(out, layer="selection", driver="GPKG")
        return {
            "output": out,
            "input_features": int(len(src)),
            "selected": int(len(sel)),
            "area_sum": round(float(sel["intersect_area"].sum()), 2),
        }

    def op_distance(self, st):
        tarr, tvalid, tprof, tt, tcrs, tres = read_raster(self.resolve_in(st["template"]))
        gdf = gpd.read_file(self.resolve_in(st["input"])).to_crs(tcrs) if tcrs else gpd.read_file(self.resolve_in(st["input"]))
        geoms = [(g, 1) for g in gdf.geometry if g is not None and not g.is_empty]
        src_mask = rasterize(geoms, out_shape=tarr.shape, transform=tt, fill=0,
                             all_touched=True, dtype="uint8").astype(bool)
        dist = distance_transform_edt(~src_mask, sampling=(abs(tres[1]), abs(tres[0])))
        valid = tvalid if tvalid.any() else np.ones(tarr.shape, dtype=bool)
        out = self.out(st["output"])
        write_raster(out, dist, valid, tprof, "float32", -9999)
        return {"output": out, "source_cells": int(src_mask.sum()),
                "min": float(dist[valid].min()), "max": float(dist[valid].max())}

    def op_slope_aspect(self, st):
        arr, valid, prof, tr, crs, res = read_raster(self.resolve_in(st["input"]))
        z = arr.copy()
        z[~valid] = np.nan
        dx, dy = abs(res[0]), abs(res[1])
        a, b, c = z[:-2, :-2], z[:-2, 1:-1], z[:-2, 2:]
        d, e, f = z[1:-1, :-2], z[1:-1, 1:-1], z[1:-1, 2:]
        g, h, i = z[2:, :-2], z[2:, 1:-1], z[2:, 2:]
        dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * dx)
        dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * dy)
        slope = np.degrees(np.arctan(np.sqrt(dzdx ** 2 + dzdy ** 2)))
        aspect = np.degrees(np.arctan2(dzdy, -dzdx))
        aspect = np.where(aspect < 0, aspect + 360, aspect)
        aspect[slope < 1e-9] = -1
        s_arr = np.full(arr.shape, -9999.0)
        a_arr = np.full(arr.shape, -9999.0)
        s_arr[1:-1, 1:-1] = slope
        a_arr[1:-1, 1:-1] = aspect
        s_valid = np.isfinite(s_arr) & (s_arr >= 0)
        a_valid = np.isfinite(a_arr) & (a_arr >= -1)
        os_ = self.out(st["output_slope"])
        oa_ = self.out(st["output_aspect"])
        write_raster(os_, s_arr, s_valid, prof, "float32", -9999)
        write_raster(oa_, a_arr, a_valid, prof, "float32", -9999)
        return {"output_slope": os_, "output_aspect": oa_,
                "slope_mean": round(float(np.nanmean(s_arr[s_valid])), 2),
                "slope_max": round(float(np.nanmax(s_arr[s_valid])), 2),
                "aspect_min": round(float(np.nanmin(a_arr[a_valid])), 2),
                "aspect_max": round(float(np.nanmax(a_arr[a_valid])), 2)}

    # ---------------- runner ----------------
    def run(self):
        steps = self.cfg.get("steps", [])
        self.log("=" * 60)
        self.log("GIS Spatial Workflow: " + self.cfg.get("name", "unnamed"))
        self.log("data_dir   : " + self.data_dir)
        self.log("output_dir : " + self.output_dir)
        self.log("=" * 60)
        summary = {"workflow": self.cfg.get("name", "unnamed"), "steps": {}, "status": "failed"}
        try:
            for i, st in enumerate(steps, 1):
                op = st.get("op")
                self.log(f"[{i}/{len(steps)}] {st.get('id', '')} : {op} ...")
                fn = getattr(self, f"op_{op}", None)
                if fn is None:
                    raise ValueError(f"unsupported op: {op}")
                res = fn(st)
                summary["steps"][st.get("id", str(i))] = res
                self.log("      -> " + json.dumps(res, ensure_ascii=False, default=str))
            summary["status"] = "success"
        except Exception as e:
            self.log("ERROR: " + repr(e))
            summary["error"] = repr(e)
            raise
        finally:
            summary["elapsed_s"] = round(time.time() - self.t0, 2)
            with open(os.path.join(self.output_dir, "结果摘要.json"), "w", encoding="utf-8") as f:
                json.dump(summary, f, ensure_ascii=False, indent=2, default=str)
            self.log("")
            self.log("=" * 60)
            self.log(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
            self.log("=" * 60)
            self.log(f"输出目录：{self.output_dir}")
            self._logf.close()
        return summary


def main():
    ap = argparse.ArgumentParser(description="Config-driven GIS spatial workflow")
    ap.add_argument("--config", required=True, help="Path to JSON config")
    args = ap.parse_args()
    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    Runner(cfg).run()


if __name__ == "__main__":
    main()