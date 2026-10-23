"""Batch-run TWODEE for every rupture point along the corridor.

Reads data/processed/rupture_points.json (from generate_rupture_points.py),
runs one friction-limited full-bore rupture per point in parallel, and writes
the 4/7/10% contours plus a report under data/processed/rupture_route/.

The raw NetCDF run directory is deleted after each point to keep disk use
bounded; only the contours and report are kept.

Usage:
  python scripts/rupture_route_batch.py --workers 10 --weather f2
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
from pyproj import Transformer

from scripts.rupture_lib.blowdown import blowdown_series_friction
from scripts.rupture_lib.dem import dem_to_grd
from scripts.rupture_lib.postprocess import extract
from scripts.rupture_lib.scenarios import WEATHER, load_pipeline_parameters

_TO_WGS84 = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True).transform
from scripts.rupture_lib.twodee_io import write_grd, write_inp, write_source, write_wind_uniform
from scripts.utils import PROCESSED_DIR

DOMAIN_M = 8000.0
DX = 20.0
NX = int(DOMAIN_M / DX)
DEFAULT_BIN = Path(__file__).parent.parent / "third_party" / "twodee-2.3" / "src" / "twodee"


def run_twodee(run_dir: Path, twodee_bin: str) -> str:
    out = subprocess.run(
        [twodee_bin, "twodee.inp"], cwd=run_dir, capture_output=True, text=True,
    )
    if out.returncode != 0 or "ABNORMAL" in out.stdout or "NORMAL TERMINATION" not in out.stdout:
        raise RuntimeError(f"TWODEE failed:\n{out.stdout}\n{out.stderr}")
    return out.stdout


def run_point(args: tuple) -> dict:
    (point, weather_name, twodee_bin, sim_s, out_s, bin_s, patch_m, out_dir) = args
    name = point["id"]
    e, n = point["e"], point["n"]
    lng, lat = _TO_WGS84(e, n)

    # Idempotent resume: points whose contours already exist are skipped, so a
    # crashed batch can be restarted without re-running everything.
    gj_out = out_dir / f"{name}.geojson"
    if gj_out.exists():
        rep_out = out_dir / f"{name}_report.json"
        area = max_extent = None
        if rep_out.exists():
            r = json.loads(rep_out.read_text())
            area = r["footprint_area_km2"].get("4.0")
            max_extent = r.get("max_extent_m")
        return {"id": name, "e": e, "n": n, "lng": lng, "lat": lat,
                "area_4pct_km2": area, "max_extent_m": max_extent}

    x0 = round(e - DOMAIN_M / 2)
    y0 = round(n - DOMAIN_M / 2)
    run_dir = PROCESSED_DIR / "rupture_runs" / name
    if run_dir.exists():
        shutil.rmtree(run_dir)
    (run_dir / "outfiles").mkdir(parents=True)

    west, south = x0, y0
    east = west + NX * DX
    north = south + NX * DX
    dem = dem_to_grd((west, south, east, north), DX, run_dir / "topography.grd")
    write_grd(run_dir / "roughness.grd", np.full(dem.shape, 0.1),
              west - DX / 2, south - DX / 2, DX)

    p = load_pipeline_parameters()
    common = dict(
        hole_diameter_m=None, feed_rate_kgs=p["feed_rate_kgs"],
        valve_closure_s=p["valve_closure_s"], bin_s=bin_s, t_end_s=float(sim_s),
    )
    bins, meta = blowdown_series_friction(
        p["p_pa"], p["t_k"], p["bore_m"], p["segment_length_m"], **common,
    )
    released_frac = meta["total_released_kg"] / (meta["inventory_kg"] + p["feed_rate_kgs"] * p["valve_closure_s"])
    write_source(run_dir / "source.dat", e, n, bins, patch_m=patch_m)
    w = WEATHER[weather_name]
    write_wind_uniform(run_dir / "wind.dat", w["u_ms"], w["v_ms"],
                       w["t_ground_c"], w["t_ref_c"], sim_s)
    write_inp(run_dir / "twodee.inp", {
        "name": name, "x0": x0, "y0": y0, "nx": NX, "ny": NX, "dx": DX,
        "sim_s": sim_s, "out_s": out_s,
        "gas_temp_c": round(p["t_k"] - 273.15, 1),
        "station_x": e, "station_y": n,
    })

    run_twodee(run_dir, twodee_bin)

    geojson, report = extract(
        run_dir / "outfiles" / f"{name}.xy.nc",
        e, n, e, n,  # no site-specific receptor for generic points
        output_interval_s=out_s,
    )
    report["source_meta"] = meta
    report["weather"] = weather_name
    report["assumptions"] = p
    report["resolution"] = {
        "output_interval_s": out_s, "source_bin_s": bin_s, "grid_dx_m": DX,
        "source_patch_m": patch_m, "sim_s": sim_s,
        "mass_released_fraction": round(released_frac, 4),
    }
    report["averaged_temperature_c"] = round(p["t_k"] - 273.15, 1)

    (out_dir / f"{name}.geojson").write_text(json.dumps(geojson))
    (out_dir / f"{name}_report.json").write_text(json.dumps(report, indent=1))
    shutil.rmtree(run_dir)  # contours are extracted; drop the NetCDF

    return {
        "id": name, "e": e, "n": n, "lng": lng, "lat": lat,
        "area_4pct_km2": report["footprint_area_km2"].get("4.0"),
        "max_extent_m": report.get("max_extent_m"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--weather", default="f2", choices=sorted(WEATHER))
    ap.add_argument("--twodee-bin", default=os.environ.get("TWODEE_BIN", str(DEFAULT_BIN)))
    ap.add_argument("--sim-s", type=int, default=7200)
    ap.add_argument("--out-s", type=int, default=60)
    ap.add_argument("--bin-s", type=float, default=30.0)
    ap.add_argument(
        "--patch-m", type=float, default=50.0,
        help="width of the square crater the gas escapes through. The 20 m "
             "patch used for the committed scenarios injects gas fast enough "
             "to leave the shallow-layer regime on flat terrain (coastal "
             "plains pile the gas up to >100 m and hang the solver). 50 m is "
             "a mid-range crater that stays numerically stable everywhere.",
    )
    ap.add_argument("--limit", type=int, default=None, help="run only the first N points")
    ap.add_argument("--points-file", default=None, help="override the points file (testing)")
    args = ap.parse_args()

    points_file = args.points_file or str(PROCESSED_DIR / "rupture_points.json")
    points = json.loads(Path(points_file).read_text())
    if args.limit:
        points = points[: args.limit]
    out_dir = PROCESSED_DIR / "rupture_route"
    out_dir.mkdir(exist_ok=True)

    jobs = [
        (p, args.weather, args.twodee_bin, args.sim_s, args.out_s, args.bin_s, args.patch_m, out_dir)
        for p in points
    ]
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_point, j): j[0]["id"] for j in jobs}
        for fut in as_completed(futures):
            pid = futures[fut]
            try:
                r = fut.result()
                results.append(r)
                print(f"ok   {pid} 4% {r['area_4pct_km2']} km2", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"FAIL {pid}: {exc}", flush=True)

    (out_dir / "summary.json").write_text(json.dumps(results, indent=1))
    ok = len(results)
    print(f"done: {ok}/{len(points)} points succeeded")


if __name__ == "__main__":
    main()
