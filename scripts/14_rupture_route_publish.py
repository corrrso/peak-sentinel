"""Publish route-wide rupture footprints to the frontend.

Copies the completed point footprints and reports from
data/processed/rupture_route/ into app/public/data/rupture_route/ and rebuilds
summary.json with lon/lat for the browser's nearest-point lookup. Points that
have not been simulated yet are skipped, so this can run incrementally.
"""

import json
import shutil
from pathlib import Path

from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed" / "rupture_route"
PUB = ROOT / "app" / "public" / "data" / "rupture_route"
_TO_WGS84 = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True).transform


def main() -> None:
    points = json.loads((ROOT / "data" / "processed" / "rupture_points.json").read_text())
    PUB.mkdir(parents=True, exist_ok=True)
    summary = []
    for p in points:
        pid = p["id"]
        gj = PROC / f"{pid}.geojson"
        if not gj.exists():
            continue
        rep = PROC / f"{pid}_report.json"
        lng, lat = _TO_WGS84(p["e"], p["n"])
        entry = {
            "id": pid, "e": p["e"], "n": p["n"], "lng": lng, "lat": lat,
            "area_4pct_km2": None, "max_extent_m": None,
        }
        if rep.exists():
            r = json.loads(rep.read_text())
            entry["area_4pct_km2"] = r["footprint_area_km2"].get("4.0")
            entry["max_extent_m"] = r.get("max_extent_m")
        summary.append(entry)
        shutil.copy2(gj, PUB / gj.name)
        if rep.exists():
            shutil.copy2(rep, PUB / rep.name)

    (PUB / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"published {len(summary)} route points")


if __name__ == "__main__":
    main()
