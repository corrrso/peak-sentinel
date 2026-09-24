"""
00_fetch_boundaries.py — Download the official Peak Cluster boundaries.

Peak Cluster republished its boundaries in September 2026. The phase 1
scoping boundary (DEF1) is unchanged; the updated project boundary (DEF2B)
replaces it as the current proposal, and a change layer records what moved
between the two.

The source is the FeatureServer behind the developer's interactive map
(peakcluster-consultation.co.uk, "Peak Cluster Interactive Map September
Update"). It is public and needs no token.

Layers:
    0   Phase 1 Scoping Boundary (DEF1 v1.2 draft, 122.3 km²)
    10  Updated Project Boundary (DEF2B, 29.7 km²)
    15  Changes to project design - DEF1 to DEF2B (13 polygons)

DEF1 is much larger than DEF2B because it covers the 300m scoping corridor
plus land needed temporarily for construction, access roads and compounds,
and the AGI search areas. DEF2B covers the permanent elements only, a
corridor roughly 100m wide. The developer excludes AGI locations from DEF2B
and will consult on them separately (Staffordshire, Derbyshire and Cheshire
in November 2026, Wirral in January 2027), so no AGI polygons exist here.

Input:  (network) Peak_Cluster_Boundary_September_Update FeatureServer
Output: data/manual/corridor_aligned.geojson       (DEF2B, primary corridor)
        data/manual/scoping_boundary_official.geojson  (DEF1)
        data/manual/def2b_changes.geojson          (DEF1 -> DEF2B changes)
        data/raw/peak_cluster/*.geojson            (cached responses)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import json

import geopandas as gpd
import requests
from shapely.geometry import shape

from scripts.utils import MANUAL_DIR, RAW_DIR, CRS_WGS84

SERVICE = (
    "https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services/"
    "Peak_Cluster_Boundary_September_Update/FeatureServer"
)

SERVICE_LABEL = "Peak_Cluster_Boundary_September_Update"

CACHE_DIR = RAW_DIR / "peak_cluster"

# Layer id -> (output filename, options)
LAYERS = {
    0: {"key": "def1", "name": "DEF1 Phase 1 Scoping Boundary"},
    10: {"key": "def2b", "name": "DEF2B Updated Project Boundary"},
    15: {"key": "changes", "name": "Changes to project design (DEF1 to DEF2B)"},
}

MAX_RECORD_COUNT = 2000


def fetch_layer(layer_id, key):
    """Fetch one layer as GeoJSON, using the raw cache when present."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"layer_{layer_id}_{key}.geojson"

    if cache_path.exists():
        print(f"  Layer {layer_id}: using cache {cache_path.name}")
        with open(cache_path) as f:
            return json.load(f)

    params = {
        "where": "1=1",
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": 4326,
        "f": "geojson",
        "resultRecordCount": MAX_RECORD_COUNT,
    }
    url = f"{SERVICE}/{layer_id}/query"
    print(f"  Layer {layer_id}: querying {url}")
    resp = requests.get(url, params=params, timeout=90)
    resp.raise_for_status()
    data = resp.json()

    if "error" in data:
        raise RuntimeError(f"Layer {layer_id} returned an error: {data['error']}")
    if data.get("exceededTransferLimit"):
        raise RuntimeError(
            f"Layer {layer_id} exceeded {MAX_RECORD_COUNT} features; "
            "pagination is needed before this data is trustworthy."
        )

    with open(cache_path, "w") as f:
        json.dump(data, f)
    print(f"  Layer {layer_id}: {len(data.get('features', []))} features cached")
    return data


def to_gdf(geojson):
    """Convert a GeoJSON FeatureCollection to a WGS84 GeoDataFrame."""
    records = []
    for feat in geojson.get("features", []):
        records.append({
            "properties": feat.get("properties", {}) or {},
            "geometry": shape(feat["geometry"]) if feat.get("geometry") else None,
        })

    if not records:
        return gpd.GeoDataFrame({"geometry": []}, crs=CRS_WGS84)

    gdf = gpd.GeoDataFrame(
        [r["properties"] for r in records],
        geometry=[r["geometry"] for r in records],
        crs=CRS_WGS84,
    )
    return gdf


def total_area_km2(gdf):
    """Dissolved area in km². ArcGIS ships duplicated nested rings, so a plain
    sum over features overstates the real footprint."""
    return gdf.to_crs(27700).union_all().area / 1e6


def main():
    print("=== 00_fetch_boundaries.py ===\n")
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)

    # ── 1. Fetch the three published layers ───────────────────────────────
    print("--- Fetching layers ---")
    gdfs = {}
    for layer_id, opt in LAYERS.items():
        gdfs[opt["key"]] = to_gdf(fetch_layer(layer_id, opt["key"]))

    def1 = gdfs["def1"]
    def2b = gdfs["def2b"]
    changes = gdfs["changes"]

    print(f"\n  DEF1   : {len(def1)} feature(s), {total_area_km2(def1):.1f} km²")
    print(f"  DEF2B  : {len(def2b)} feature(s), {total_area_km2(def2b):.1f} km²")
    print(f"  Changes: {len(changes)} polygons, "
          f"{changes.to_crs(27700).area.sum() / 1e6:.2f} km²")

    # ── 2. DEF2B becomes the primary corridor ─────────────────────────────
    # Downstream scripts read corridor_aligned.geojson via load_corridor(),
    # so writing DEF2B here switches the whole pipeline to the current
    # boundary in one place.
    print("\n--- Writing data/manual/ ---")

    corridor = def2b.copy()
    corridor["name"] = "Peak Cluster Updated Project Boundary (DEF2B)"
    corridor["source"] = f"{SERVICE_LABEL} layer 10"
    corridor["version"] = "DEF2B (September 2026)"
    corridor["type"] = "project_boundary"
    corridor = corridor[["name", "source", "version", "type", "geometry"]]
    _save(corridor, MANUAL_DIR / "corridor_aligned.geojson")

    scoping = def1.copy()
    scoping["name"] = "Peak Cluster Phase 1 Scoping Boundary"
    scoping["source"] = f"{SERVICE_LABEL} layer 0"
    scoping["version"] = "DEF1 v1.2 (draft)"
    scoping["type"] = "scoping_boundary"
    scoping = scoping[["name", "source", "version", "type", "geometry"]]
    _save(scoping, MANUAL_DIR / "scoping_boundary_official.geojson")

    # ── 3. Change polygons, with a readable title ─────────────────────────
    change_out = changes.copy()
    change_out["name"] = change_out["DEF2B_Reference"]
    change_out["narrative"] = change_out["Change_Narrative"]
    # The one AGI-related change is the North Feeder removal; tag it so the
    # frontend can call it out without string matching in the browser.
    change_out["category"] = [
        "agi" if "AGI" in str(ref) else "route"
        for ref in change_out["DEF2B_Reference"]
    ]
    keep = [c for c in ["name", "category", "narrative", "geometry"]
            if c in change_out.columns]
    change_out = change_out[keep]
    _save(change_out, MANUAL_DIR / "def2b_changes.geojson")

    # ── 4. Summary ────────────────────────────────────────────────────────
    print("\n--- Change summary ---")
    for _, row in change_out.sort_values("name").iterrows():
        marker = "AGI  " if row["category"] == "agi" else "route"
        print(f"  [{marker}] {row['name']}")

    print("\n  Note: the service publishes no AGI search areas and no route")
    print("  sections. The North Feeder AGI was removed, not relocated.")

    print("\n=== Done! ===")


def _save(gdf, path):
    gdf.to_file(path, driver="GeoJSON")
    print(f"  Saved {path.name}: {len(gdf)} feature(s)")


if __name__ == "__main__":
    main()
