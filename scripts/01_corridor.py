"""
01_corridor.py — Build the corridor, buffers, AGI/BVS sites and section layers.

The primary corridor is Peak Cluster's November 2026 project boundary
(data/manual/corridor_aligned.geojson, written by 00_fetch_boundaries.py).
That boundary is the maximum area within which permanent infrastructure and
temporary construction, access and mitigation works may be located, so it is
wider than the permanent pipeline corridor alone.

AGI, BVS and section positions are the ones published for the November 2026
consultation. The phase 1 scoping boundary and the September 2026 change
polygons are no longer part of the map output.

Input:  data/manual/corridor_aligned.geojson          (November 2026 boundary)
        data/manual/agi_sites_official.geojson          (8 AGIs)
        data/manual/bvs_sites_official.geojson          (11 BVSs)
        data/manual/route_sections_official.geojson     (9 sections)
        data/manual/construction_official.geojson       (construction)
        data/manual/cultural_heritage_official.geojson  (heritage polygons)
        data/manual/listed_buildings_official.geojson   (listed buildings)
Output: data/processed/corridor.geojson
        data/processed/corridor_500m.geojson
        data/processed/corridor_1km.geojson
        data/processed/corridor_buffered.geojson
        data/processed/agi_sites.geojson
        data/processed/bvs_sites.geojson
        data/processed/route_sections.geojson
        data/processed/construction.geojson
        data/processed/cultural_heritage.geojson
        data/processed/listed_buildings.geojson
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import geopandas as gpd
from shapely.geometry import Point
from scripts.utils import (
    load_corridor, save_geojson, to_bng,
    buffer_meters, MANUAL_DIR, PROCESSED_DIR, CRS_WGS84, CRS_BNG,
)

NOV26_SOURCE = (
    "Peak_Cluster_Nov26_AGOL_Project_Info FeatureServer "
    "(November 2026 consultation)"
)

# Buffer rings the frontend draws, widest first.
BUFFER_RINGS = [("2km", 2000), ("1km", 1000), ("500m", 500)]

# Attributes the service does not carry. The nominal footprints and vent-stack
# heights come from the November 2026 Project Information Pack and the AGI
# popups on the official map. `height_m` is left empty where the developer has
# not published a stack height, rather than inventing one.
AGI_META = {
    "Coastal AGI": {
        "type": "coastal",
        "height_m": 10,
        "height_note": "Vent stack up to 10m; final height to be confirmed",
        "footprint": "80m x 80m",
        "description": (
            "Smaller coastal AGI replacing the phase 1 compressor station "
            "proposal, with a vent stack of up to 10m. Handoff to Morecambe "
            "Net Zero offshore."
        ),
        "staffed": True,
    },
    "Central Feeder AGI": {
        "type": "feeder",
        "height_m": None,
        "height_note": "Vent stack height not published",
        "footprint": "80m x 80m",
        "description": (
            "Connects the Hope, Tunstead and Cauldon pipelines. Typical AGI "
            "footprint about 80m x 80m."
        ),
    },
    "Hope AGI": {
        "type": "capture",
        "height_m": 10,
        "height_note": "Vent stack 5-10m; 10m maximum",
        "footprint": "100m x 100m",
        "description": (
            "Breedon Hope cement works capture facility. Typical capture-plant "
            "AGI footprint about 100m x 100m."
        ),
    },
    "Tunstead AGI": {
        "type": "capture",
        "height_m": 10,
        "height_note": "Vent stack 5-10m; 10m maximum",
        "footprint": "100m x 100m",
        "description": (
            "Tarmac Tunstead and Buxton Lime capture facilities. Typical "
            "capture-plant AGI footprint about 100m x 100m."
        ),
    },
    "Cauldon AGI": {
        "type": "capture",
        "height_m": 10,
        "height_note": "Vent stack 5-10m; 10m maximum",
        "footprint": "100m x 100m",
        "description": (
            "Holcim Cauldon cement works capture facility. Typical "
            "capture-plant AGI footprint about 100m x 100m."
        ),
    },
    "Connection AGI 1": {
        "type": "connection",
        "height_m": None,
        "height_note": "Vent stack height not published",
        "footprint": "80m x 80m",
        "description": "Future capture plant connection, south east of Middlewich.",
    },
    "Connection AGI 2": {
        "type": "connection",
        "height_m": None,
        "height_note": "Vent stack height not published",
        "footprint": "80m x 80m",
        "description": "Future capture plant connection, north east of Backford.",
    },
    "Connection AGI 3": {
        "type": "connection",
        "height_m": None,
        "height_note": "Vent stack height not published",
        "footprint": "80m x 80m",
        "description": "Future capture plant connection, north east of Ledsham.",
    },
}


def main():
    print("=== 01_corridor.py ===\n")

    # ── 1. Load and merge the current project boundary ────────────────────
    corridor_gdf = load_corridor()
    print(f"Loaded {len(corridor_gdf)} corridor polygon(s) from corridor_aligned.geojson")

    corridor_gdf["dissolve_key"] = 1
    merged = corridor_gdf.dissolve(by="dissolve_key").reset_index(drop=True)
    merged["name"] = "Peak Cluster Project Boundary (November 2026)"
    merged["source"] = NOV26_SOURCE
    merged["version"] = "November 2026 consultation"
    merged = merged[["name", "source", "version", "geometry"]]

    geom = merged.geometry.iloc[0]
    area_km2 = to_bng(merged).union_all().area / 1e6
    print(f"Merged corridor: {geom.geom_type}, area ~{area_km2:.1f} km²")
    if geom.geom_type == "MultiPolygon":
        print(f"  {len(geom.geoms)} sub-polygons (sheets may not overlap)")

    save_geojson(merged, PROCESSED_DIR / "corridor.geojson")

    # ── 2. Buffers ────────────────────────────────────────────────────────
    print("\nGenerating buffers...")
    buf_500 = buffer_meters(merged, 500)
    buf_500["name"] = "Corridor 500m buffer"
    save_geojson(buf_500[["name", "geometry"]], PROCESSED_DIR / "corridor_500m.geojson")

    buf_1k = buffer_meters(merged, 1000)
    buf_1k["name"] = "Corridor 1km buffer"
    save_geojson(buf_1k[["name", "geometry"]], PROCESSED_DIR / "corridor_1km.geojson")

    # Single file with all rings: the frontend filters on the `buffer` field.
    rings = []
    for label, distance in BUFFER_RINGS:
        ring = buffer_meters(merged, distance)
        rings.append({
            "name": f"Corridor {label} buffer",
            "buffer": label,
            "geometry": ring.geometry.iloc[0],
        })
    ring_gdf = gpd.GeoDataFrame(rings, crs=CRS_BNG)
    save_geojson(ring_gdf, PROCESSED_DIR / "corridor_buffered.geojson")

    # ── 3. AGI sites ──────────────────────────────────────────────────────
    print("\nCreating AGI sites...")
    agi_path = MANUAL_DIR / "agi_sites_official.geojson"
    if not agi_path.exists():
        raise SystemExit(
            f"Missing {agi_path.name}. Run 00_fetch_boundaries.py first."
        )
    agi_source = gpd.read_file(agi_path)

    agi_records = []
    for _, row in agi_source.iterrows():
        name = str(row["name"])
        meta = AGI_META.get(name)
        if meta is None:
            meta = {
                "type": "agi",
                "height_m": None,
                "height_note": "Vent stack height not published",
                "footprint": "not published",
                "description": "AGI published in the November 2026 consultation.",
            }
        agi_records.append({
            "name": name,
            "type": meta["type"],
            "height_m": meta["height_m"],
            "height_note": meta["height_note"],
            "footprint": meta["footprint"],
            "description": meta["description"],
            "staffed": meta.get("staffed", False),
            "popup": row.get("popup"),
            "global_id": row.get("global_id"),
            "source": row.get("source"),
            "geometry": Point(row.geometry.x, row.geometry.y),
        })

    agi_gdf = gpd.GeoDataFrame(agi_records, crs=CRS_WGS84)
    save_geojson(agi_gdf, PROCESSED_DIR / "agi_sites.geojson")

    # ── 4. BVS sites ──────────────────────────────────────────────────────
    print("\nCreating BVS sites...")
    bvs_path = MANUAL_DIR / "bvs_sites_official.geojson"
    if not bvs_path.exists():
        raise SystemExit(
            f"Missing {bvs_path.name}. Run 00_fetch_boundaries.py first."
        )
    bvs_source = gpd.read_file(bvs_path)

    bvs_records = []
    for i, row in bvs_source.iterrows():
        bvs_records.append({
            "name": f"BVS {i + 1}",
            "type": "block_valve_station",
            "footprint": "25m x 25m",
            "height_m": 3,
            "estimated": False,
            "popup": row.get("popup"),
            "global_id": row.get("global_id"),
            "source": row.get("source"),
            "geometry": Point(row.geometry.x, row.geometry.y),
        })

    bvs_gdf = gpd.GeoDataFrame(bvs_records, crs=CRS_WGS84)
    save_geojson(bvs_gdf, PROCESSED_DIR / "bvs_sites.geojson")

    # ── 5. Project sections ───────────────────────────────────────────────
    print("\nLoading project sections...")
    sections_path = MANUAL_DIR / "route_sections_official.geojson"
    if not sections_path.exists():
        raise SystemExit(
            f"Missing {sections_path.name}. Run 00_fetch_boundaries.py first."
        )
    sections_gdf = gpd.read_file(sections_path)
    sections_gdf["geometry"] = sections_gdf.geometry.buffer(0)
    sections_gdf["section"] = sections_gdf["section"].astype(int)
    sections_gdf["phase"] = "November 2026"
    sections_gdf["provenance"] = (
        "November 2026 consultation sections, published 12 November 2026."
    )
    keep = [
        "name", "section", "section_label", "description",
        "popup", "link", "source", "phase", "provenance", "geometry",
    ]
    sections_gdf = sections_gdf[keep].sort_values("section").reset_index(drop=True)
    save_geojson(sections_gdf, PROCESSED_DIR / "route_sections.geojson")

    # ── 6. Construction and cultural heritage ─────────────────────────────
    print("\nProcessing construction and heritage layers...")
    corridor_union = merged.to_crs(CRS_BNG).union_all()

    construction_path = MANUAL_DIR / "construction_official.geojson"
    if not construction_path.exists():
        raise SystemExit(
            f"Missing {construction_path.name}. Run 00_fetch_boundaries.py first."
        )
    construction = gpd.read_file(construction_path)
    construction["area_ha"] = (
        construction.to_crs(CRS_BNG).area / 10000
    ).round(1)
    construction = construction[
        ["category", "category_label", "name", "popup",
         "source", "area_ha", "geometry"]
    ]
    save_geojson(construction, PROCESSED_DIR / "construction.geojson")

    heritage_path = MANUAL_DIR / "cultural_heritage_official.geojson"
    if not heritage_path.exists():
        raise SystemExit(
            f"Missing {heritage_path.name}. Run 00_fetch_boundaries.py first."
        )
    heritage = gpd.read_file(heritage_path)
    heritage["area_ha"] = (
        heritage.to_crs(CRS_BNG).area / 10000
    ).round(1)
    heritage = heritage[
        ["category", "category_label", "name", "popup",
         "source", "area_ha", "geometry"]
    ]
    save_geojson(heritage, PROCESSED_DIR / "cultural_heritage.geojson")

    listed_path = MANUAL_DIR / "listed_buildings_official.geojson"
    if not listed_path.exists():
        raise SystemExit(
            f"Missing {listed_path.name}. Run 00_fetch_boundaries.py first."
        )
    listed = gpd.read_file(listed_path)
    listed["distance_m"] = (
        listed.to_crs(CRS_BNG).geometry.distance(corridor_union)
    ).round(0)
    listed = listed[
        ["category", "category_label", "name", "grade", "popup",
         "source", "distance_m", "geometry"]
    ]
    save_geojson(listed, PROCESSED_DIR / "listed_buildings.geojson")

    # ── 7. Remove outputs from the superseded September map ───────────────
    for stale in ("scoping_boundary_def1.geojson", "def2b_changes.geojson"):
        path = PROCESSED_DIR / stale
        if path.exists():
            path.unlink()
            print(f"  Removed superseded {stale}")

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
