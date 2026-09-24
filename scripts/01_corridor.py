"""
01_corridor.py — Build the corridor, buffers, AGI/BVS sites and section layers.

The primary corridor is the DEF2B updated project boundary published in
September 2026 (data/manual/corridor_aligned.geojson, written by
00_fetch_boundaries.py). The superseded DEF1 phase 1 scoping boundary is
carried alongside as a reference layer so the wider construction footprint
stays visible, and the DEF1 to DEF2B change polygons are published so users
can see what moved.

Input:  data/manual/corridor_aligned.geojson          (DEF2B, primary)
        data/manual/scoping_boundary_official.geojson (DEF1, reference)
        data/manual/def2b_changes.geojson             (DEF1 to DEF2B)
        data/manual/route_sections_official.geojson   (DEF1 phase 1 sections)
Output: data/processed/corridor.geojson
        data/processed/corridor_500m.geojson
        data/processed/corridor_1km.geojson
        data/processed/corridor_buffered.geojson
        data/processed/scoping_boundary_def1.geojson
        data/processed/def2b_changes.geojson
        data/processed/agi_sites.geojson
        data/processed/bvs_sites.geojson
        data/processed/route_sections.geojson
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import re

import geopandas as gpd
from shapely.geometry import Point
from scripts.utils import (
    load_corridor, load_geojson, save_geojson, to_bng,
    buffer_meters, MANUAL_DIR, PROCESSED_DIR, CRS_WGS84, CRS_BNG,
)

# ── AGI Sites (from EIA Scoping Report + Factsheet 3) ──────────────────────
# Approximate coordinates extracted from project documents. The September
# 2026 update publishes no AGI search areas: AGI locations are excluded from
# DEF2B and go to consultation in November 2026 (Staffordshire, Derbyshire,
# Cheshire) and January 2027 (Wirral), so these remain the phase 1 positions.
#
# The North Feeder AGI (south of Chapel-en-le-Frith) is NOT listed: the
# developer removed it and its search area in DEF2B, moving the connection
# point back to the Tunstead AGI. See the "North Feeder AGI Removal"
# polygon in def2b_changes.geojson.
AGI_SITES = [
    {
        "name": "Potential Coastal AGI Location (Landfall)",
        "type": "coastal",
        "lng": -3.1328, "lat": 53.4081,
        "height_m": 50,
        "footprint": "300m x 180m",
        "description": "Compression, metering & handoff to Morecambe Net Zero offshore. 50m vent stack. Landfall zone option.",
        "staffed": True,
    },
    {
        "name": "Potential Coastal AGI Location (Inland)",
        "type": "coastal",
        "lng": -3.1448, "lat": 53.3899,
        "height_m": 50,
        "footprint": "300m x 180m",
        "description": "Compression, metering & handoff to Morecambe Net Zero offshore. 50m vent stack. Inland zone option.",
        "staffed": True,
    },
    {
        "name": "Potential Connection AGI 3 Location",
        "type": "connection",
        "lng": -2.9909, "lat": 53.2828,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Future capture plant connection (west Ellesmere Port area)",
    },
    {
        "name": "Potential Connection AGI 2 Location",
        "type": "connection",
        "lng": -2.8871, "lat": 53.2469,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Future capture plant connection (south Ellesmere Port area)",
    },
    {
        "name": "Potential Connection AGI 1 Location",
        "type": "connection",
        "lng": -2.3835, "lat": 53.2077,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Future capture plant connection (Holmes Chapel area)",
    },
    {
        "name": "Potential Central Feeder AGI Location",
        "type": "feeder",
        "lng": -2.1720, "lat": 53.2406,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Consolidates North Feeder + Cauldon pipelines (SW Macclesfield)",
    },
    {
        "name": "Potential Hope AGI Location",
        "type": "capture",
        "lng": -1.7549, "lat": 53.3373,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Breedon Hope cement works capture facility",
    },
    {
        "name": "Potential Tunstead AGI Location",
        "type": "capture",
        "lng": -1.8550, "lat": 53.2689,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Tarmac Tunstead + Buxton Lime capture facilities. Receives the connection point that the removed North Feeder AGI used to handle.",
    },
    {
        "name": "Potential Cauldon AGI Location",
        "type": "capture",
        "lng": -1.8711, "lat": 53.0425,
        "height_m": 15,
        "footprint": "100m x 100m",
        "description": "Holcim Cauldon cement works capture facility",
    },
]

DEF2B_SOURCE = "Peak_Cluster_Boundary_September_Update FeatureServer (DEF2B, September 2026)"

# Buffer rings the frontend draws, widest first.
BUFFER_RINGS = [("2km", 2000), ("1km", 1000), ("500m", 500)]

# Peak Cluster writes its change narratives in the first person ("We've moved
# the proposed pipeline route..."). Those are the applicant's own words, so the
# pipeline keeps them verbatim in `narrative`, but the map must not read as
# though this project is speaking for the developer. Each change also gets a
# `summary` in the third person, attributed to Peak Cluster.
CHANGE_SUMMARIES = {
    "Abbey Green Route Change":
        "Peak Cluster moved the route to pass south of Abbey Green, near Leek, "
        "rather than north of it, before running alongside the A523 toward Leek "
        "Old Road. It says the change followed environmental assessments and "
        "consultation feedback.",
    "Calveley Hall Lane Route Change":
        "Peak Cluster moved the route to cross Calveley Hall Lane, near "
        "Calveley, further south. It says this reduces how close the pipeline "
        "comes to homes south of Calveley Church.",
    "Tilstone Bank Route Change":
        "Peak Cluster moved the route from Tilstone Bank to Tiverton. It says "
        "the new line is more direct, keeps further from homes, and avoids "
        "several road crossings.",
    "Huxley Route Change":
        "Peak Cluster moved the route from north of Huxley to south of it. It "
        "says the revised line is slightly longer but further from both Huxley "
        "and Hargrave.",
    "Eaton Golf Club Route Change":
        "Peak Cluster moved the route away from the Crocky Trail and Eaton Golf "
        "Course, running north of Hargrave and Cotton Abbotts instead. It says "
        "this avoids crossing the Shropshire Union Canal twice and reduces "
        "disruption to recreation during construction.",
    "Holmes Chapel Route Change":
        "Peak Cluster moved the route south of Cranage, Holmes Chapel and "
        "Middlewich toward Sandbach. It says the change keeps the pipeline "
        "further from homes, amenity spaces and archaeological sites.",
    "Gawsworth Route Change":
        "Peak Cluster moved the route near Gawsworth and Moss Houses, diverting "
        "northwest after North Rode. It says this avoids land earmarked for "
        "future development.",
    "Guilden Sutton Route Change":
        "Peak Cluster moved the route east of Guilden Sutton to avoid Hooks "
        "Wood, and took a more direct line between Mickle Trafford and Hoole "
        "Village to avoid Hoole Tar Pits.",
    "Two Mills Route Change":
        "Peak Cluster moved the route south of Two Mills, away from "
        "Capenhurst. It says this increases separation from Capenhurst and "
        "makes room for a proposed energy storage scheme.",
    "Dove Holes Route Change":
        "Peak Cluster removed the route section from Peak Forest to north of "
        "Dove Holes, connecting Breedon's Hope and Tarmac's Tunstead works to "
        "the south instead. It says this shortens the pipeline and avoids "
        "difficult terrain near Dove Holes and Chapel-en-Frith.",
    "Hilltop Route Change":
        "Peak Cluster moved the route along Eccles Road between Whaley Bridge "
        "and Chapel-en-Frith to the northeast. It says this reflects a better "
        "understanding of land use.",
    "Thingwall Route Change":
        "Peak Cluster moved the route east toward Storeton. It says the new "
        "alignment gives the space and geometry needed for trenchless crossings "
        "of the railway and nearby watercourses.",
    "North Feeder AGI Removal":
        "Peak Cluster removed the proposed North Feeder AGI and its search area "
        "between Chapel-en-Frith and Dove Holes. It says the ground was "
        "unsuitable and that a design review let it move the connection point "
        "back to the Tunstead AGI.",
}

# Applied when a change is published that has no written summary yet, so a new
# narrative still reaches the map without the first person. Peak Cluster's text
# uses curly apostrophes (’), so those are normalised before matching.
FIRST_PERSON_REWRITES = [
    (r"\bWe've\b", "Peak Cluster has"),
    (r"\bWe have\b", "Peak Cluster has"),
    (r"\bWe\b", "Peak Cluster"),
    (r"\bwe've\b", "it has"),
    (r"\bwe have\b", "it has"),
    (r"\bwe\b", "it"),
    (r"\bus\b", "it"),
    (r"\bour\b", "its"),
    (r"\bOur\b", "Its"),
]


def third_person(text):
    """Recast a first-person change narrative as Peak Cluster's own action."""
    text = str(text or "").replace("\u2019", "'").replace("\u2018", "'")
    for pattern, replacement in FIRST_PERSON_REWRITES:
        text = re.sub(pattern, replacement, text)
    return text


def summarise_change(name, narrative):
    """Return the attributed third-person summary for a change."""
    if name in CHANGE_SUMMARIES:
        return CHANGE_SUMMARIES[name]
    return third_person(str(narrative or ""))


def main():
    print("=== 01_corridor.py ===\n")

    # ── 1. Load and merge the corridor (DEF2B) ────────────────────────────
    corridor_gdf = load_corridor()
    print(f"Loaded {len(corridor_gdf)} corridor polygon(s) from corridor_aligned.geojson")

    corridor_gdf["dissolve_key"] = 1
    merged = corridor_gdf.dissolve(by="dissolve_key")
    merged = merged.reset_index(drop=True)
    merged["name"] = "Peak Cluster Updated Project Boundary (DEF2B)"
    merged["source"] = DEF2B_SOURCE
    merged = merged[["name", "source", "geometry"]]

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

    # ── 3. DEF1 reference boundary and the change polygons ────────────────
    print("\nLoading reference layers...")

    def1_path = MANUAL_DIR / "scoping_boundary_official.geojson"
    if def1_path.exists():
        def1 = gpd.read_file(def1_path)
        # ArcGIS ships this as one polygon plus many duplicate rings nested
        # inside it, which is an invalid geometry and renders unpredictably.
        # Dissolving collapses the duplicates and yields valid parts.
        def1["dissolve_key"] = 1
        def1 = def1.dissolve(by="dissolve_key").reset_index(drop=True)
        def1["name"] = "Phase 1 Scoping Boundary (DEF1)"
        def1["note"] = (
            "Superseded by the updated project boundary. Includes land for "
            "construction, access and the phase 1 AGI search areas."
        )
        keep = [c for c in ["name", "note", "geometry"] if c in def1.columns]
        save_geojson(def1[keep], PROCESSED_DIR / "scoping_boundary_def1.geojson")
    else:
        print(f"  WARNING: {def1_path.name} missing, skipping DEF1 reference layer")

    changes_path = MANUAL_DIR / "def2b_changes.geojson"
    if changes_path.exists():
        changes = gpd.read_file(changes_path)
        # Keep the applicant's verbatim wording in `narrative` for provenance,
        # and add an attributed third-person restatement for the map to show.
        changes["summary"] = [
            summarise_change(name, narrative)
            for name, narrative in zip(changes["name"], changes["narrative"])
        ]
        save_geojson(changes, PROCESSED_DIR / "def2b_changes.geojson")
    else:
        print(f"  WARNING: {changes_path.name} missing, skipping change layer")

    # ── 4. AGI sites ──────────────────────────────────────────────────────
    print("\nCreating AGI sites...")
    agi_records = []
    for site in AGI_SITES:
        agi_records.append({
            "name": site["name"],
            "type": site["type"],
            "height_m": site["height_m"],
            "footprint": site["footprint"],
            "description": site["description"],
            "staffed": site.get("staffed", False),
            "geometry": Point(site["lng"], site["lat"]),
        })

    agi_gdf = gpd.GeoDataFrame(agi_records, crs=CRS_WGS84)
    save_geojson(agi_gdf, PROCESSED_DIR / "agi_sites.geojson")

    # ── 5. BVS sites (estimated at ~16km intervals along corridor) ────────
    print("\nEstimating BVS positions...")
    corridor_bng = to_bng(merged)
    geom_bng = corridor_bng.geometry.iloc[0]

    if geom_bng.geom_type == "MultiPolygon":
        largest = max(geom_bng.geoms, key=lambda g: g.area)
    else:
        largest = geom_bng

    exterior = largest.exterior
    total_len = exterior.length
    print(f"  Corridor perimeter: {total_len/1000:.1f} km")

    # Estimated only. The developer has not published BVS locations; they go
    # to consultation alongside AGIs in November 2026 and January 2027.
    bvs_interval_m = 16000
    n_bvs = max(1, int(total_len / 2 / bvs_interval_m))  # perimeter/2 ≈ route length

    bvs_records = []
    for i in range(n_bvs):
        frac = (i + 0.5) / n_bvs
        pt_on_ring = exterior.interpolate(frac * total_len / 2)
        cx, cy = largest.centroid.x, largest.centroid.y
        bvs_x = pt_on_ring.x * 0.7 + cx * 0.3
        bvs_y = pt_on_ring.y * 0.7 + cy * 0.3

        bvs_pt_bng = Point(bvs_x, bvs_y)
        if not largest.contains(bvs_pt_bng):
            bvs_pt_bng = largest.exterior.interpolate(
                largest.exterior.project(bvs_pt_bng)
            )

        bvs_records.append({
            "name": f"BVS {i + 1}",
            "type": "block_valve_station",
            "footprint": "50m x 50m",
            "height_m": 3,
            "estimated": True,
            "geometry": bvs_pt_bng,
        })

    bvs_gdf = gpd.GeoDataFrame(bvs_records, crs=CRS_BNG)
    save_geojson(bvs_gdf, PROCESSED_DIR / "bvs_sites.geojson")

    # ── 6. Route sections (DEF1 phase 1, no DEF2B replacement exists) ─────
    print("\nLoading official route sections...")
    sections_path = MANUAL_DIR / "route_sections_official.geojson"
    if sections_path.exists():
        sections_gdf = gpd.read_file(sections_path)
        if "Name" in sections_gdf.columns:
            sections_gdf = sections_gdf.rename(columns={"Name": "name"})

        section_nums = []
        for i, row in sections_gdf.iterrows():
            name = row.get("name", "")
            parts = name.split(":")
            if parts[0].strip().startswith("Section"):
                try:
                    section_nums.append(int(parts[0].strip().split()[-1]))
                except ValueError:
                    section_nums.append(i + 1)
            else:
                section_nums.append(i + 1)
        sections_gdf["section"] = section_nums

        # These sections were published for the phase 1 consultation and have
        # no DEF2B equivalent. Sections 1, 2 and 3 are defined by the North
        # Feeder AGI, which the September 2026 update removed.
        sections_gdf["phase"] = "DEF1 (phase 1)"
        sections_gdf["provenance"] = (
            "Phase 1 consultation route sections. Superseded by the DEF2B "
            "updated project boundary; see def2b_changes.geojson."
        )
        superseded = sections_gdf["name"].str.contains(
            "North Feeder|Dove Holes", case=False, na=False
        )
        sections_gdf["stale_note"] = ""
        sections_gdf.loc[superseded, "stale_note"] = (
            "Refers to the North Feeder AGI, removed in the September 2026 "
            "update. The pipeline connection point moved to the Tunstead AGI."
        )
        save_geojson(sections_gdf, PROCESSED_DIR / "route_sections.geojson")
    else:
        print("  WARNING: No official sections file, falling back to corridor polygons")
        sections = []
        for i, (_, row) in enumerate(corridor_gdf.iterrows()):
            sections.append({
                "name": row.get("name", f"Section {i+1}"),
                "section": i + 1,
                "phase": "DEF1 (phase 1)",
                "geometry": row.geometry,
            })
        sections_gdf = gpd.GeoDataFrame(sections, crs=CRS_WGS84)
        save_geojson(sections_gdf, PROCESSED_DIR / "route_sections.geojson")

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
