"""
03_viewshed.py — Viewshed analysis for AGI visibility.

Computes where the Coastal AGI's vent stack would be visible from, using
line-of-sight analysis on the DEM. The November 2026 consultation reduced the
proposed stack from 50m to a maximum of 10m, which is the height modelled here.

Input:  DEM tiles (LIDAR 1m, downsampled)
        data/processed/agi_sites.geojson
Output: data/processed/viewshed_coastal.geojson
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.features import shapes
from shapely.geometry import MultiPolygon, Polygon, box, shape
from shapely.ops import unary_union
import geopandas as gpd
from pyproj import Transformer

from scripts.utils import (
    load_geojson, save_geojson, find_tif_files,
    PROCESSED_DIR, LIDAR_DIR, CRS_BNG, CRS_WGS84,
)

VIEWSHED_RADIUS_M = 10000  # 10km analysis radius
TARGET_HEIGHT_M = 10       # Coastal AGI vent stack (maximum)
OBSERVER_HEIGHT_M = 1.7    # Person standing
DOWNSAMPLE = 10            # ~10m resolution for speed
NODATA = -9999


def compute_viewshed(dem, target_row, target_col, target_height,
                     observer_height, max_dist_cells):
    """Binary viewshed from the AGI stack to an observer at ground level.

    Walks outward along a fan of azimuths and keeps the highest terrain slope
    seen so far. A cell is visible when its observer eye is above that horizon;
    the cell then raises the horizon for everything behind it. This is the
    standard radial viewshed and is O(radius) per azimuth instead of checking
    every cell against every other cell.
    """
    rows, cols = dem.shape
    visible = np.zeros((rows, cols), dtype=np.uint8)

    target_elev = dem[target_row, target_col] + target_height
    if target_elev <= NODATA + 1000:
        return visible

    # 7200 azimuths put a sample roughly every 0.9 cells at the 10 km edge.
    n_azimuths = 7200
    for k in range(n_azimuths):
        theta = 2 * math.pi * k / n_azimuths
        dx = math.cos(theta)
        dy = math.sin(theta)
        max_slope = -math.inf

        for r in range(1, max_dist_cells + 1):
            row = int(round(target_row + dy * r))
            col = int(round(target_col + dx * r))
            if row < 0 or row >= rows or col < 0 or col >= cols:
                break

            terrain = dem[row, col]
            if terrain <= NODATA + 1000:
                continue

            terrain_slope = (terrain - target_elev) / r
            eye_slope = (terrain + observer_height - target_elev) / r
            if eye_slope >= max_slope:
                visible[row, col] = 1
            if terrain_slope > max_slope:
                max_slope = terrain_slope

    return visible


def main():
    print("=== 03_viewshed.py ===\n")

    # ── 1. Load the Coastal AGI position ──────────────────────────────────
    agi = load_geojson(PROCESSED_DIR / "agi_sites.geojson")
    coastal = agi[agi["type"] == "coastal"].iloc[0]
    print(f"Coastal AGI: {coastal['name']}")
    print(f"  Position: {coastal.geometry.x:.4f}, {coastal.geometry.y:.4f}")
    print(f"  Stack height: {TARGET_HEIGHT_M}m")

    # Convert to BNG
    transformer = Transformer.from_crs(CRS_WGS84, CRS_BNG, always_xy=True)
    agi_x, agi_y = transformer.transform(coastal.geometry.x, coastal.geometry.y)
    print(f"  BNG: {agi_x:.0f}, {agi_y:.0f}")

    # ── 2. Load and merge DEM tiles near the AGI ──────────────────────────
    tifs = find_tif_files(LIDAR_DIR)

    analysis_box = box(
        agi_x - VIEWSHED_RADIUS_M, agi_y - VIEWSHED_RADIUS_M,
        agi_x + VIEWSHED_RADIUS_M, agi_y + VIEWSHED_RADIUS_M
    )

    relevant_tifs = []
    for tif in tifs:
        with rasterio.open(tif) as src:
            b = src.bounds
            tile_box = box(b.left, b.bottom, b.right, b.top)
            if tile_box.intersects(analysis_box):
                relevant_tifs.append(tif)

    print(f"\n{len(relevant_tifs)} LIDAR tiles within {VIEWSHED_RADIUS_M/1000:.0f}km of AGI")

    if not relevant_tifs:
        print("ERROR: No DEM tiles cover the Coastal AGI area.")
        return

    datasets = [rasterio.open(t) for t in relevant_tifs]
    mosaic, mosaic_transform = merge(datasets, res=(DOWNSAMPLE, DOWNSAMPLE), nodata=NODATA)
    mosaic_crs = datasets[0].crs
    for ds in datasets:
        ds.close()

    dem = mosaic[0]
    print(f"DEM: {dem.shape[1]}x{dem.shape[0]} at ~{DOWNSAMPLE}m resolution")
    valid = dem[dem > NODATA + 1000]
    print(f"Elevation: {valid.min():.1f}m to {valid.max():.1f}m")

    # ── 3. Find AGI position in the DEM grid ──────────────────────────────
    inv_transform = ~mosaic_transform
    agi_col, agi_row = [int(x) for x in inv_transform * (agi_x, agi_y)]
    print(f"AGI pixel position: row={agi_row}, col={agi_col}")

    if not (0 <= agi_row < dem.shape[0] and 0 <= agi_col < dem.shape[1]):
        print("ERROR: AGI position is outside DEM extent!")
        return

    agi_ground_elev = dem[agi_row, agi_col]
    print(f"AGI ground elevation: {agi_ground_elev:.1f}m")

    # ── 4. Compute viewshed ───────────────────────────────────────────────
    max_dist_cells = int(VIEWSHED_RADIUS_M / DOWNSAMPLE)
    print(f"\nComputing viewshed (radius={max_dist_cells} cells)...")
    print("  This may take a few minutes...")

    visible = compute_viewshed(
        dem, agi_row, agi_col,
        TARGET_HEIGHT_M, OBSERVER_HEIGHT_M,
        max_dist_cells
    )

    n_visible = np.sum(visible)
    area_km2 = n_visible * DOWNSAMPLE * DOWNSAMPLE / 1e6
    print(f"  Visible cells: {n_visible}")
    print(f"  Visible area: {area_km2:.1f} km²")

    # ── 5. Polygonize visible area ────────────────────────────────────────
    print("\nPolygonizing...")
    MIN_FRAGMENT_AREA_M2 = 1000
    polys = []
    for geom_dict, value in shapes(visible, transform=mosaic_transform):
        if value == 1:
            poly = shape(geom_dict)
            if poly.area > MIN_FRAGMENT_AREA_M2:
                polys.append({
                    "geometry": poly,
                    "area_km2": round(poly.area / 1e6, 2),
                    "target": "Coastal AGI (10m stack)",
                    "observer_height_m": OBSERVER_HEIGHT_M,
                    "analysis_radius_km": VIEWSHED_RADIUS_M / 1000,
                })

    print(f"  {len(polys)} viewshed polygons")

    if polys:
        # Dissolve the ray-sampled cells into one geometry. Keeping 1,500
        # separate polygons made the frontend layer large and the per-postcode
        # point-in-polygon test very slow.
        merged = unary_union([p["geometry"] for p in polys])
        print(f"  dissolved area: {merged.area / 1e6:.2f} km²")

        # Drop only sub-metre sliver holes. Larger holes are real terrain
        # shadows and must stay, or the layer overstates visibility.
        if merged.geom_type == "Polygon":
            parts = [merged]
        else:
            parts = list(merged.geoms)
        cleaned = []
        for part in parts:
            holes = [ring for ring in part.interiors
                     if Polygon(ring).area >= 1.0]
            cleaned.append(Polygon(part.exterior, holes))
        merged = MultiPolygon(cleaned) if len(cleaned) > 1 else cleaned[0]
        vs_gdf = gpd.GeoDataFrame([{
            "area_km2": round(merged.area / 1e6, 2),
            "target": "Coastal AGI (10m stack)",
            "observer_height_m": OBSERVER_HEIGHT_M,
            "analysis_radius_km": VIEWSHED_RADIUS_M / 1000,
            "geometry": merged,
        }], crs=mosaic_crs)
        save_geojson(vs_gdf, PROCESSED_DIR / "viewshed_coastal.geojson")
    else:
        empty = gpd.GeoDataFrame(
            columns=["area_km2", "target", "geometry"], crs=mosaic_crs
        )
        save_geojson(empty, PROCESSED_DIR / "viewshed_coastal.geojson")

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
