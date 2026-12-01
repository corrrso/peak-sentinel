"""Batch-run TWODEE for every rupture point along the corridor.

Reads data/processed/rupture_points.json (from generate_rupture_points.py),
runs one friction-limited full-bore rupture per point in parallel, and writes
the 4/7/10% contours plus a report under data/processed/rupture_route/.

The raw NetCDF run directory is deleted after each point to keep disk use
bounded; only the contours and report are kept.

The default 20 m crater matches the committed Arrowe Park / Greasby scenarios.
At 20 m resolution that crater is a single grid cell, and on very flat ground
(coastal plains) the gas piles up and the solver can hang. Those points are
caught by a wall-clock timeout and re-run at 10 m resolution, where the same
20 m crater spans 2x2 cells and stays stable.

Usage:
  python scripts/rupture_route_batch.py --workers 10 --patch-m 20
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
DEFAULT_DX = 20.0
RETRY_DX = 10.0  # used only when the 20 m grid hangs on flat ground
DEFAULT_BIN = Path(__file__).parent.parent / "third_party" / "twodee-2.3" / "src" / "twodee"


class TWODEETimeout(Exception):
    """TWODEE exceeded the wall-clock budget (usual cause: gas piling up)."""


def run_twodee(run_dir: Path, twodee_bin: str, timeout_s: float) -> str:
    try:
        out = subprocess.run(
            [twodee_bin, "twodee.inp"], cwd=run_dir,
            capture_output=True, text=True, timeout=timeout_s,
        )
    except subprocess.TimeoutExpired as exc:
        raise TWODEETimeout(str(exc)) from exc
    if out.returncode != 0 or "ABNORMAL" in out.stdout or "NORMAL TERMINATION" not in out.stdout:
        raise RuntimeError(f"TWODEE failed:\n{out.stdout}\n{out.stderr}")
    return out.stdout


def _simulate_at(
    point, weather_name, twodee_bin, sim_s, out_s, bin_s, patch_m, out_dir,
    dx, timeout_s, segment_m=None,
) -> dict:
    name = point["id"]
    e, n = point["e"], point["n"]
    lng, lat = _TO_WGS84(e, n)

    nx = int(round(DOMAIN_M / dx))
    x0 = round(e - DOMAIN_M / 2)
    y0 = round(n - DOMAIN_M / 2)
    run_dir = PROCESSED_DIR / "rupture_runs" / name
    if run_dir.exists():
        shutil.rmtree(run_dir)
    (run_dir / "outfiles").mkdir(parents=True)

    west, south = x0, y0
    east = west + nx * dx
    north = south + nx * dx
    dem = dem_to_grd((west, south, east, north), dx, run_dir / "topography.grd")
    write_grd(run_dir / "roughness.grd", np.full(dem.shape, 0.1),
              west - dx / 2, south - dx / 2, dx)

    p = load_pipeline_parameters()
    # The isolated section is bounded by the AGI/BVS positions on the
    # November 2026 map, so each point carries its own length. Fall back to
    # the generic spacing only where the geometry could not supply one.
    seg_m = segment_m if segment_m else p["segment_length_m"]
    common = dict(
        hole_diameter_m=None, feed_rate_kgs=p["feed_rate_kgs"],
        valve_closure_s=p["valve_closure_s"], bin_s=bin_s, t_end_s=float(sim_s),
    )
    bins, meta = blowdown_series_friction(
        p["p_pa"], p["t_k"], p["bore_m"], seg_m, **common,
    )
    released_frac = meta["total_released_kg"] / (meta["inventory_kg"] + p["feed_rate_kgs"] * p["valve_closure_s"])
    write_source(run_dir / "source.dat", e, n, bins, patch_m=patch_m)
    w = WEATHER[weather_name]
    write_wind_uniform(run_dir / "wind.dat", w["u_ms"], w["v_ms"],
                       w["t_ground_c"], w["t_ref_c"], sim_s)
    write_inp(run_dir / "twodee.inp", {
        "name": name, "x0": x0, "y0": y0, "nx": nx, "ny": nx, "dx": dx,
        "sim_s": sim_s, "out_s": out_s,
        "gas_temp_c": round(p["t_k"] - 273.15, 1),
        "station_x": e, "station_y": n,
        "minimal_output": True,  # only the concentration fields the extractor reads
    })

    run_twodee(run_dir, twodee_bin, timeout_s)

    geojson, report = extract(
        run_dir / "outfiles" / f"{name}.xy.nc",
        e, n, e, n,  # no site-specific receptor for generic points
        output_interval_s=out_s,
    )
    report["source_meta"] = meta
    report["weather"] = weather_name
    report["assumptions"] = p
    report["resolution"] = {
        "output_interval_s": out_s, "source_bin_s": bin_s, "grid_dx_m": dx,
        "source_patch_m": patch_m, "sim_s": sim_s,
        "mass_released_fraction": round(released_frac, 4),
        "simulated_on_retry_grid": dx == RETRY_DX,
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


def run_point(args: tuple) -> dict:
    (point, weather_name, twodee_bin, sim_s, out_s, bin_s, patch_m, out_dir,
     dx, timeout_s, segment_m) = args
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

    try:
        return _simulate_at(point, weather_name, twodee_bin, sim_s, out_s, bin_s,
                            patch_m, out_dir, dx, timeout_s, segment_m)
    except TWODEETimeout:
        # Very flat ground can stall the 20 m grid. Re-run on the 10 m grid,
        # where the same 20 m crater covers 2x2 cells and stays stable.
        print(f"NOTE {name}: timeout at {dx:.0f} m, retrying at {RETRY_DX:.0f} m", flush=True)
        return _simulate_at(point, weather_name, twodee_bin, sim_s, out_s, bin_s,
                            patch_m, out_dir, RETRY_DX, timeout_s * 4, segment_m)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--weather", default="f2", choices=sorted(WEATHER))
    ap.add_argument("--twodee-bin", default=os.environ.get("TWODEE_BIN", str(DEFAULT_BIN)))
    ap.add_argument("--sim-s", type=int, default=7200)
    ap.add_argument("--out-s", type=int, default=60)
    ap.add_argument("--bin-s", type=float, default=30.0)
    ap.add_argument(
        "--patch-m", type=float, default=20.0,
        help="width of the square crater the gas escapes through. The default "
             "20 m matches the committed Arrowe Park / Greasby scenarios.",
    )
    ap.add_argument("--dx", type=float, default=DEFAULT_DX)
    ap.add_argument(
        "--timeout-s", type=float, default=7200.0,
        help="wall-clock budget per point. Points that exceed it (flat ground "
             "stalling the solver) are retried at 10 m resolution.",
    )
    ap.add_argument("--limit", type=int, default=None, help="run only the first N points")
    ap.add_argument("--points-file", default=None, help="override the points file (testing)")
    ap.add_argument("--out-dir", default=None, help="override the output directory (testing)")
    ap.add_argument(
        "--segments-file", default=None,
        help="per-point section lengths from generate_rupture_segments.py. "
             "Without it every point falls back to the generic 16 km spacing.",
    )
    args = ap.parse_args()

    points_file = args.points_file or str(PROCESSED_DIR / "rupture_points.json")
    points = json.loads(Path(points_file).read_text())
    if args.limit:
        points = points[: args.limit]
    out_dir = Path(args.out_dir) if args.out_dir else PROCESSED_DIR / "rupture_route"
    out_dir.mkdir(parents=True, exist_ok=True)

    segments_file = args.segments_file or str(PROCESSED_DIR / "rupture_segments.json")
    seg_by_id: dict[str, float] = {}
    seg_path = Path(segments_file)
    if seg_path.exists():
        for row in json.loads(seg_path.read_text()):
            if row.get("section_m"):
                seg_by_id[row["id"]] = float(row["section_m"])
        print(f"loaded section lengths for {len(seg_by_id)} points", flush=True)

    jobs = [
        (p, args.weather, args.twodee_bin, args.sim_s, args.out_s, args.bin_s,
         args.patch_m, out_dir, args.dx, args.timeout_s, seg_by_id.get(p["id"]))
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
