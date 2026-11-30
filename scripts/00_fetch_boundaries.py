"""
00_fetch_boundaries.py — Download Peak Cluster's current project data.

Peak Cluster opened its November 2026 consultation on 12 November 2026. The
current map is the "Peak Cluster Interactive Map Nov26" Experience, backed by
three feature services: project information, construction information and
cultural heritage.

The phase 1 scoping boundary (DEF1) is still on the project service. It is
saved here for provenance and for tests that compare the current boundary with
the old one, but it is no longer drawn on our map.

The services are shared through ArcGIS Online proxy items. Direct requests to
utility.arcgis.com return 403 unless they carry the referer used by the public
Experience Builder app, so every request sets it.

Project layers:
    127  Updated Project Boundary (35.6 km²)
    79   Phase 1 Scoping Boundary (DEF1, 122.3 km²)
    128  Above ground installations (8 points)
    124  Block valve stations (11 points)
    126  Project sections (9 polygons)

Construction layers:
    151  Main construction compounds
    152  Temporary laydown areas
    154  Trenchless crossing compounds
    153  Trenchless crossing working areas
    155  Temporary construction access routes
    156  Existing roads requiring temporary upgrade

Cultural heritage layers:
    158  Scheduled monuments
    161  Listed buildings (points, paginated)
    162  Conservation areas
    163  Registered battlefields
    164  Registered parks and gardens

Construction and heritage are clipped to a 3 km buffer around the project
boundary. The full national heritage geometries would otherwise dominate the
manual data, and features beyond 3 km are not relevant to the pipeline.

Input:  (network) Peak_Cluster_Nov26_AGOL_Project_Info,
        Peak_Cluster_Nov26_AGOL_Construction and
        Peak_Cluster_Nov26_AGOL_Cultural_Heritage FeatureServers
Output: data/manual/corridor_aligned.geojson            (current boundary)
        data/manual/scoping_boundary_official.geojson   (DEF1, provenance)
        data/manual/agi_sites_official.geojson          (8 AGIs)
        data/manual/bvs_sites_official.geojson          (11 BVSs)
        data/manual/route_sections_official.geojson     (9 sections)
        data/manual/construction_official.geojson       (construction)
        data/manual/cultural_heritage_official.geojson  (heritage polygons)
        data/manual/listed_buildings_official.geojson   (listed buildings)
        data/raw/peak_cluster/nov26/                    (cached responses)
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
    "https://utility.arcgis.com/usrsvcs/servers/"
    "322065825b8145a08265876ebeecb622/rest/services/"
    "Peak_Cluster_Nov26_AGOL_Project_Info/FeatureServer"
)
SERVICE_LABEL = "Peak_Cluster_Nov26_AGOL_Project_Info"

CONSTRUCTION_SERVICE = (
    "https://utility.arcgis.com/usrsvcs/servers/"
    "f0f2c0fd94e946be95c1e4eda31de6f4/rest/services/"
    "Peak_Cluster_Nov26_AGOL_Construction/FeatureServer"
)
CONSTRUCTION_LABEL = "Peak_Cluster_Nov26_AGOL_Construction"

HERITAGE_SERVICE = (
    "https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services/"
    "Peak_Cluster_Nov26_AGOL_Cultural_Heritage/FeatureServer"
)
HERITAGE_LABEL = "Peak_Cluster_Nov26_AGOL_Cultural_Heritage"

# The public Experience Builder app sends this referer. Without it the proxy
# answers 403 even though the item itself is public.
HEADERS = {"Referer": "https://experience.arcgis.com/"}

CACHE_DIR = RAW_DIR / "peak_cluster" / "nov26"

# Construction and heritage are clipped to this radius around the boundary.
CLIP_BUFFER_M = 3000

# Layer id -> cache key and human label.
LAYERS = {
    127: {"key": "boundary", "name": "Updated Project Boundary"},
    79: {"key": "def1", "name": "Phase 1 Scoping Boundary"},
    128: {"key": "agis", "name": "Above ground installations (AGIs)"},
    124: {"key": "bvs", "name": "Block valve stations (BVSs)"},
    126: {"key": "sections", "name": "Project sections"},
}

CONSTRUCTION_LAYERS = {
    151: {"key": "main_compounds", "label": "Main construction compound"},
    152: {"key": "laydown", "label": "Temporary laydown area"},
    154: {"key": "trenchless_compounds", "label": "Trenchless crossing compound"},
    153: {"key": "trenchless_areas", "label": "Trenchless crossing working area"},
    155: {"key": "access_routes", "label": "Temporary construction access route"},
    156: {"key": "road_upgrades", "label": "Existing road requiring temporary upgrade"},
}

HERITAGE_LAYERS = {
    158: {"key": "scheduled_monuments", "label": "Scheduled monument"},
    162: {"key": "conservation_areas", "label": "Conservation area"},
    163: {"key": "battlefields", "label": "Registered battlefield"},
    164: {"key": "parks_gardens", "label": "Registered park and garden"},
}

LISTED_BUILDINGS_LAYER = 161
LISTED_BUILDINGS_LABEL = "Listed building"

MAX_RECORD_COUNT = 2000


def fetch_layer(service, layer_id, key, cache_subdir="", headers=None,
                extra_params=None, paginate=False):
    """Fetch one layer as GeoJSON, using the raw cache when present.

    `paginate` is needed for the listed-buildings layer, which has more than
    the service's 2,000-record page limit. The other layers fit in one page.
    """
    cache_dir = CACHE_DIR / cache_subdir if cache_subdir else CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"layer_{layer_id}_{key}.geojson"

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
    if extra_params:
        params.update(extra_params)

    url = f"{service}/{layer_id}/query"
    print(f"  Layer {layer_id}: querying {url}")

    if paginate:
        features = []
        offset = 0
        while True:
            params["resultOffset"] = offset
            resp = requests.get(
                url, params=params, headers=headers or {}, timeout=90
            )
            resp.raise_for_status()
            data = resp.json()
            if "error" in data:
                raise RuntimeError(
                    f"Layer {layer_id} returned an error: {data['error']}"
                )
            page = data.get("features", [])
            features.extend(page)
            print(f"    {len(features)} feature(s) fetched")
            if len(page) < MAX_RECORD_COUNT:
                break
            offset += MAX_RECORD_COUNT
        data = {"type": "FeatureCollection", "features": features}
    else:
        resp = requests.get(
            url, params=params, headers=headers or {}, timeout=90
        )
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            raise RuntimeError(
                f"Layer {layer_id} returned an error: {data['error']}"
            )
        if data.get("exceededTransferLimit"):
            raise RuntimeError(
                f"Layer {layer_id} exceeded {MAX_RECORD_COUNT} features; "
                "set paginate=True before this data is trustworthy."
            )

    with open(cache_path, "w") as f:
        json.dump(data, f)
    print(f"  Layer {layer_id}: {len(data.get('features', []))} features cached")
    return data


def fetch_metadata():
    """Save the project service metadata alongside the cached layers."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / "service_metadata.json"
    if path.exists():
        return
    resp = requests.get(f"{SERVICE}?f=pjson", headers=HEADERS, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"Service metadata returned an error: {data['error']}")
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"  Saved {path.name}")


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


def clip_to_buffer(gdf, boundary, buffer_m):
    """Clip to a metric buffer around the project boundary."""
    if len(gdf) == 0:
        return gdf
    gdf = gdf.copy()
    # ArcGIS ships nested duplicate shells on some polygons. Do not buffer
    # points: a zero-radius buffer collapses them to empty geometry.
    polygon_mask = gdf.geom_type.isin(["Polygon", "MultiPolygon"])
    gdf.loc[polygon_mask, "geometry"] = (
        gdf.loc[polygon_mask, "geometry"].buffer(0)
    )
    corridor = boundary.to_crs(27700).union_all()
    clipped = gpd.clip(gdf.to_crs(27700), corridor.buffer(buffer_m))
    return clipped.to_crs(CRS_WGS84)


def main():
    print("=== 00_fetch_boundaries.py ===\n")
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)

    # ── 1. Fetch the project layers ───────────────────────────────────────
    print("--- Fetching project layers ---")
    fetch_metadata()
    gdfs = {}
    for layer_id, opt in LAYERS.items():
        gdfs[opt["key"]] = to_gdf(
            fetch_layer(SERVICE, layer_id, opt["key"], headers=HEADERS)
        )

    boundary = gdfs["boundary"]
    def1 = gdfs["def1"]
    agis = gdfs["agis"]
    bvs = gdfs["bvs"]
    sections = gdfs["sections"]

    print(f"\n  Boundary: {len(boundary)} feature(s), "
          f"{total_area_km2(boundary):.1f} km²")
    print(f"  DEF1    : {len(def1)} feature(s), {total_area_km2(def1):.1f} km²")
    print(f"  AGIs    : {len(agis)} point(s)")
    print(f"  BVSs    : {len(bvs)} point(s)")
    print(f"  Sections: {len(sections)} polygon(s)")

    # ── 2. The current boundary becomes the primary corridor ──────────────
    # Downstream scripts read corridor_aligned.geojson via load_corridor(),
    # so writing the November boundary here switches the whole pipeline to
    # the current consultation boundary in one place.
    print("\n--- Writing data/manual/ ---")

    corridor = boundary.copy()
    corridor["name"] = "Peak Cluster Project Boundary (November 2026)"
    corridor["source"] = f"{SERVICE_LABEL} layer 127"
    corridor["version"] = "November 2026 consultation"
    corridor["type"] = "project_boundary"
    corridor = corridor[["name", "source", "version", "type", "geometry"]]
    _save(corridor, MANUAL_DIR / "corridor_aligned.geojson")

    # DEF1 is no longer shown, but it remains the reference for the change
    # from phase 1 and for the tests that check what moved.
    scoping = def1.copy()
    scoping["name"] = "Peak Cluster Phase 1 Scoping Boundary"
    scoping["source"] = f"{SERVICE_LABEL} layer 79"
    scoping["version"] = "DEF1 v1.2 (draft, October 2025)"
    scoping["type"] = "scoping_boundary"
    scoping["note"] = (
        "Superseded by the November 2026 project boundary. Includes land for "
        "construction, access and the phase 1 AGI search areas."
    )
    scoping = scoping[
        ["name", "source", "version", "type", "note", "geometry"]
    ]
    _save(scoping, MANUAL_DIR / "scoping_boundary_official.geojson")

    # ── 3. AGIs and BVSs ──────────────────────────────────────────────────
    agi_out = agis.rename(columns={
        "NAME": "name",
        "POPUP": "popup",
        "GlobalId": "global_id",
    }).copy()
    agi_out["source"] = f"{SERVICE_LABEL} layer 128"
    agi_out = agi_out[["name", "popup", "global_id", "source", "geometry"]]
    _save(agi_out, MANUAL_DIR / "agi_sites_official.geojson")

    bvs_out = bvs.rename(columns={
        "NAME": "name",
        "POPUP": "popup",
        "GlobalId": "global_id",
    }).copy()
    bvs_out["source"] = f"{SERVICE_LABEL} layer 124"
    bvs_out = bvs_out[["name", "popup", "global_id", "source", "geometry"]]
    _save(bvs_out, MANUAL_DIR / "bvs_sites_official.geojson")

    # ── 4. Project sections ───────────────────────────────────────────────
    section_out = sections.rename(columns={
        "Name": "name",
        "SECTION": "section_label",
        "DESC_": "description",
        "NUMBER": "section",
        "POPUP": "popup",
        "LINK": "link",
    }).copy()
    section_out["source"] = f"{SERVICE_LABEL} layer 126"
    section_out["phase"] = "November 2026"
    section_out = section_out.sort_values("section").reset_index(drop=True)
    # ArcGIS ships these as nested duplicate shells and one self-intersecting
    # ring. buffer(0) repairs them to valid polygons without moving the edges.
    section_out["geometry"] = section_out.geometry.buffer(0)
    section_out = section_out[
        ["name", "section", "section_label", "description",
         "popup", "link", "source", "phase", "geometry"]
    ]
    _save(section_out, MANUAL_DIR / "route_sections_official.geojson")

    # ── 5. Construction information ───────────────────────────────────────
    print("\n--- Fetching construction layers ---")
    construction_records = []
    for layer_id, opt in CONSTRUCTION_LAYERS.items():
        layer = to_gdf(
            fetch_layer(
                CONSTRUCTION_SERVICE, layer_id, opt["key"],
                cache_subdir="construction", headers=HEADERS,
            )
        )
        for _, row in layer.iterrows():
            construction_records.append({
                "category": opt["key"],
                "category_label": opt["label"],
                "name": row.get("NAME"),
                "popup": row.get("POPUP"),
                "source": f"{CONSTRUCTION_LABEL} layer {layer_id}",
                "geometry": row.geometry,
            })

    construction = gpd.GeoDataFrame(construction_records, crs=CRS_WGS84)
    construction = clip_to_buffer(construction, boundary, CLIP_BUFFER_M)
    _save(construction, MANUAL_DIR / "construction_official.geojson")

    # ── 6. Cultural heritage polygons ─────────────────────────────────────
    print("\n--- Fetching cultural heritage layers ---")
    heritage_records = []
    for layer_id, opt in HERITAGE_LAYERS.items():
        layer = to_gdf(
            fetch_layer(
                HERITAGE_SERVICE, layer_id, opt["key"],
                cache_subdir="heritage",
            )
        )
        for _, row in layer.iterrows():
            heritage_records.append({
                "category": opt["key"],
                "category_label": opt["label"],
                "name": row.get("NAME"),
                "popup": row.get("POPUP"),
                "source": f"{HERITAGE_LABEL} layer {layer_id}",
                "geometry": row.geometry,
            })

    heritage = gpd.GeoDataFrame(heritage_records, crs=CRS_WGS84)
    heritage = clip_to_buffer(heritage, boundary, CLIP_BUFFER_M)
    _save(heritage, MANUAL_DIR / "cultural_heritage_official.geojson")

    # ── 7. Listed buildings (paginated) ───────────────────────────────────
    print("\n--- Fetching listed buildings ---")
    xmin, ymin, xmax, ymax = boundary.total_bounds
    pad = 0.05  # roughly 5 km, then clipped to 3 km below
    envelope = f"{xmin - pad},{ymin - pad},{xmax + pad},{ymax + pad}"
    listed = to_gdf(
        fetch_layer(
            HERITAGE_SERVICE, LISTED_BUILDINGS_LAYER, "listed_buildings",
            cache_subdir="heritage",
            extra_params={
                "geometry": envelope,
                "geometryType": "esriGeometryEnvelope",
                "inSR": 4326,
                "spatialRel": "esriSpatialRelIntersects",
            },
            paginate=True,
        )
    )
    listed = listed.rename(columns={
        "NAME": "name",
        "POPUP": "popup",
        "Grade": "grade",
    }).copy()
    listed["category"] = "listed_building"
    listed["category_label"] = LISTED_BUILDINGS_LABEL
    listed["source"] = f"{HERITAGE_LABEL} layer {LISTED_BUILDINGS_LAYER}"
    listed = listed[
        ["category", "category_label", "name", "grade",
         "popup", "source", "geometry"]
    ]
    listed = clip_to_buffer(listed, boundary, CLIP_BUFFER_M)
    _save(listed, MANUAL_DIR / "listed_buildings_official.geojson")

    # ── 8. Summary ────────────────────────────────────────────────────────
    print("\n--- Summary ---")
    print(f"  AGIs: {len(agi_out)}")
    print(f"  BVSs: {len(bvs_out)}")
    print(f"  Sections: {len(section_out)}")
    print(f"  Construction: {len(construction)}")
    print(f"  Heritage polygons: {len(heritage)}")
    print(f"  Listed buildings: {len(listed)}")

    print("\n  The September 2026 DEF2B change layer is retained in "
          "data/manual/ as historical provenance. It is no longer part of "
          "the pipeline output.")

    print("\n=== Done! ===")


def _save(gdf, path):
    gdf.to_file(path, driver="GeoJSON")
    print(f"  Saved {path.name}: {len(gdf)} feature(s)")


if __name__ == "__main__":
    main()
