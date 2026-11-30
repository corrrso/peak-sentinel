"""
13_publish_frontend.py — Mirror processed data into the frontend.

The frontend reads app/public/data/, which is committed. Copying by hand let
the two drift: the viewshed was written as viewshed_coastal.geojson while the
map asked for viewshed_wirral.geojson, so that layer kept serving a stale file
with no error anywhere. This script is the one place that decides what the
frontend sees.

Every top-level GeoJSON and JSON file in data/processed is mirrored, and any
mirrored file in app/public/data that the pipeline no longer produces is
removed. GeoJSON coordinates are snapped to a 1e-6 degree grid on the way out,
which is about 11cm and far below what the map can draw. That takes roughly
40% off the larger layers without touching the full-precision files in
data/processed.

The combined protected-sites layer is also simplified by ~2m before snapping.
It carries eight designation types and the raw geometry was 36MB, which is too
much to load before the map appears. At the zooms the map uses, 2m is well
below one pixel. The single union fill used behind the per-site outlines gets
the same treatment.

Snapping uses shapely's set_precision rather than rounding each coordinate.
Rounding independently can push neighbouring vertices across each other and
turn a valid polygon into a self-intersecting one, which it did to the
corridor. set_precision snaps consistently and never made any layer less valid
than its processed source. The rupture/ subdirectory is owned by
12_rupture_publish.py and is left alone.

Input:  data/processed/*.geojson, *.json
Output: app/public/data/ (mirrored, coordinates rounded)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import shutil

import geopandas as gpd
from shapely import set_precision

from scripts.utils import PROCESSED_DIR

PUBLIC_DIR = Path(__file__).parent.parent / "app" / "public" / "data"

MIRRORED_SUFFIXES = {".geojson", ".json"}

# ~11cm at UK latitudes. The map draws at metre scale at best.
COORD_GRID_DEG = 1e-6

# Display-only simplification for the layer that carries all eight statutory
# designations. About 2m, which is sub-pixel at the map's zoom levels.
SIMPLIFY_DEG = {
    "env_constraints.geojson": 2e-5,
    "env_constraints_fill.geojson": 2e-5,
}


def snapped(geometry):
    """Snap a geometry's coordinates to the display grid."""
    if geometry is None or geometry.is_empty:
        return geometry
    return set_precision(geometry, COORD_GRID_DEG)


def published_files(directory):
    return {
        p.name for p in directory.iterdir()
        if p.is_file() and p.suffix in MIRRORED_SUFFIXES
    }


def main():
    print("=== 13_publish_frontend.py ===\n")

    if not PROCESSED_DIR.exists():
        raise SystemExit(f"Missing {PROCESSED_DIR}; run the pipeline first.")

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)

    sources = sorted(
        p for p in PROCESSED_DIR.iterdir()
        if p.is_file() and p.suffix in MIRRORED_SUFFIXES
    )
    if not sources:
        raise SystemExit(f"No processed data found in {PROCESSED_DIR}.")

    print(f"--- Publishing {len(sources)} files to {PUBLIC_DIR} ---")
    published_bytes = 0
    for src in sources:
        dest = PUBLIC_DIR / src.name
        if src.suffix == ".geojson":
            # Read and rewrite rather than copy so coordinates get snapped.
            gdf = gpd.read_file(src)
            tolerance = SIMPLIFY_DEG.get(src.name)
            if tolerance:
                gdf["geometry"] = gdf.geometry.simplify(
                    tolerance, preserve_topology=True
                )
            gdf["geometry"] = gdf.geometry.apply(snapped)
            gdf.to_file(dest, driver="GeoJSON")
        else:
            shutil.copy2(src, dest)
        published_bytes += dest.stat().st_size

    # Remove frontend copies the pipeline no longer produces, so a renamed
    # output cannot linger and mask the new one.
    stale = published_files(PUBLIC_DIR) - {p.name for p in sources}
    for name in sorted(stale):
        (PUBLIC_DIR / name).unlink()
        print(f"  Removed stale {name}")

    print(f"\n  {len(sources)} files published ({published_bytes / 1024 / 1024:.1f} MB)")
    if stale:
        print(f"  {len(stale)} stale file(s) removed")

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
