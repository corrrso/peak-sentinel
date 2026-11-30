"""
05_constraints.py — Download and clip environmental designations.

Downloads the statutory designations Natural England publishes: SAC, SPA and
Ramsar (international), then SSSI, NNR and LNR (national), plus Ancient
Woodland and National Park. The scoping report searches international sites
within 15 km of the boundary and national sites within 5 km, so those are the
buffers used here. Whole site boundaries are kept. Liverpool Bay SPA is left
out of the filled map layer because it covers 2,527 km2 of open sea; see
MAP_LAYER_EXCLUDE.

Input:  data/processed/corridor.geojson
Output: data/processed/env_sac.geojson
        data/processed/env_spa.geojson
        data/processed/env_ramsar.geojson
        data/processed/env_sssi.geojson
        data/processed/env_nnr.geojson
        data/processed/env_lnr.geojson
        data/processed/env_ancient_woodland.geojson
        data/processed/env_national_park.geojson
        data/processed/env_conflicts.geojson
        data/processed/env_constraints.geojson  (all designations, one file
                                                 for the frontend layer)
        data/processed/env_constraints_fill.geojson  (single union fill so
                                                      overlaps do not darken)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import math
import re

import geopandas as gpd
import pandas as pd
import requests
import json
from shapely import make_valid
from shapely.geometry import MultiPolygon, shape

from scripts.utils import (
    load_geojson, save_geojson, to_bng, clip_to_corridor,
    PROCESSED_DIR, RAW_DIR, CRS_WGS84, CRS_BNG,
)

NE_DIR = RAW_DIR / "natural_england"
NE_DIR.mkdir(parents=True, exist_ok=True)

# Natural England ArcGIS REST API endpoints. "buffer_km" follows the scoping
# report: international sites within 15 km, national sites within 5 km.
NE_DATASETS = {
    "sac": {
        "name": "Special Areas of Conservation",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/Special_Areas_of_Conservation_England/FeatureServer/0/query",
        "name_field": "SAC_NAME",
        "buffer_km": 15.0,
    },
    "spa": {
        "name": "Special Protection Areas",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/Special_Protection_Areas_England/FeatureServer/0/query",
        "name_field": "SPA_NAME",
        "buffer_km": 15.0,
    },
    "ramsar": {
        "name": "Ramsar Sites",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/Ramsar_England/FeatureServer/0/query",
        "name_field": "NAME",
        "buffer_km": 15.0,
    },
    "sssi": {
        "name": "Sites of Special Scientific Interest",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/SSSI_England/FeatureServer/0/query",
        "name_field": "NAME",
        "buffer_km": 5.0,
    },
    "nnr": {
        "name": "National Nature Reserves",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/National_Nature_Reserves_England/FeatureServer/0/query",
        "name_field": "NAME",
        "buffer_km": 5.0,
    },
    "lnr": {
        "name": "Local Nature Reserves",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/Local_Nature_Reserves_England/FeatureServer/0/query",
        "name_field": "NAME",
        "buffer_km": 5.0,
    },
    "ancient_woodland": {
        "name": "Ancient Woodland",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/Ancient_Woodland_England/FeatureServer/0/query",
        "name_field": "NAME",
        "buffer_km": 5.0,
    },
    "national_park": {
        "name": "National Parks",
        "url": "https://services.arcgis.com/JJzESW51TqeY9uat/arcgis/rest/services/National_Parks_England/FeatureServer/0/query",
        "name_field": "NAME",
        "buffer_km": 5.0,
    },
}

MIN_OVERLAP_HA = 0.01   # > 100 m²

# Liverpool Bay SPA covers 2,527 km2 of open sea. Drawing it whole would tint
# most of the Irish Sea, and clipping it to the 15 km buffer produced a fake
# semicircle in open water. Keep it in env_spa.geojson for analysis, but leave
# it out of the filled frontend layer.
MAP_LAYER_EXCLUDE = {
    "spa": {"Liverpool Bay"},
}

# A single site is often several designations with almost the same boundary.
# The Dee is SAC, SPA, Ramsar and SSSI; the Mersey estuary is SPA, Ramsar and
# SSSI. Drawing each one separately stacks green fills and crossing outlines,
# so the frontend layer dissolves them into one polygon per site.
DISSOLVE_DESIGNATIONS = {"sac", "spa", "ramsar", "sssi", "nnr", "lnr"}

# The North Wirral Foreshore SSSI is the SSSI component of the Mersey Narrows
# & North Wirral Foreshore SPA/Ramsar site, but its name does not say so.
SITE_ALIASES = {
    "north wirral foreshore": "mersey narrows and north wirral foreshore",
}


def search_bbox(bounds, buffer_km):
    """Bounding box that contains the corridor plus buffer_km on every side."""
    mid_lat = (bounds[1] + bounds[3]) / 2
    pad_lat = buffer_km / 111.0
    pad_lon = buffer_km / (111.0 * math.cos(math.radians(mid_lat)))
    return [
        bounds[0] - pad_lon,
        bounds[1] - pad_lat,
        bounds[2] + pad_lon,
        bounds[3] + pad_lat,
    ]


def download_features_in_bbox(url, bbox_wgs84, name_field, max_features=2000):
    """
    Query ArcGIS REST API for features within a bounding box.
    Returns a GeoDataFrame.
    """
    xmin, ymin, xmax, ymax = bbox_wgs84

    params = {
        "where": "1=1",
        "geometry": json.dumps({"xmin": xmin, "ymin": ymin, "xmax": xmax, "ymax": ymax, "spatialReference": {"wkid": 4326}}),
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "outSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": name_field,
        "f": "geojson",
        "resultRecordCount": max_features,
    }

    print(f"    Querying API...")
    resp = requests.get(url, params=params, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    # ArcGIS reports a bad field name or an oversized request as a 200 with an
    # error body and no "features" key. Treating that as "no designations
    # found" silently produced empty layers, so fail loudly instead.
    if "error" in data:
        raise RuntimeError(
            f"ArcGIS query failed for {url}: {data['error'].get('message')} "
            f"{data['error'].get('details')}"
        )

    if "features" not in data or len(data["features"]) == 0:
        return gpd.GeoDataFrame(columns=["name", "geometry"], crs=CRS_WGS84)

    features = data["features"]
    print(f"    Got {len(features)} features")

    records = []
    for f in features:
        geom = shape(f["geometry"])
        props = f.get("properties", {}) or {}
        name = props.get(name_field) or props.get("NAME") or "Unknown"
        records.append({"name": name, "geometry": geom})

    return gpd.GeoDataFrame(records, crs=CRS_WGS84)


def find_conflicts(clipped_bng, corridor_union, key, dataset_name):
    """Find designations that directly intersect the corridor, returning conflict records."""
    conflicts = []
    intersections = clipped_bng.intersection(corridor_union)
    overlap_ha = intersections.area / 10000

    mask = overlap_ha > MIN_OVERLAP_HA
    for idx in clipped_bng[mask].index:
        row = clipped_bng.loc[idx]
        conflicts.append({
            "name": row.get("name", "Unknown"),
            "designation": key,
            "designation_name": dataset_name,
            "overlap_ha": round(overlap_ha[idx], 2),
            "risk_note": f"Scoping boundary intersects {dataset_name}",
            "geometry": row.geometry,
        })
    return conflicts


def site_key(name):
    """Normalise a site name so designations of the same place group together."""
    key = str(name).strip().lower()
    key = re.sub(r"^the\s+", "", key)
    key = re.sub(r"\s+(sssi|sac|spa|ramsar|nnr|lnr)$", "", key)
    key = key.replace("&", " and ")
    key = re.sub(r"[^a-z0-9]+", " ", key).strip()
    return SITE_ALIASES.get(key, key)


def display_name(names):
    """Pick the cleanest name from a group of designations."""
    cleaned = [n.title() if n.isupper() else n for n in names if str(n).strip()]
    plain = [
        n for n in cleaned
        if not re.search(r"\b(SSSI|SAC|SPA|Ramsar|NNR|LNR)\b", n, re.IGNORECASE)
    ]
    pool = plain or cleaned
    return sorted(pool, key=lambda n: (len(n), n))[0]


def dissolve_statutory_sites(all_env):
    """Merge designations that describe the same site into one polygon.

    Ancient woodland and the national park stay as individual features: they
    are wider landscape layers rather than site designations.
    """
    statutory = all_env[all_env["designation"].isin(DISSOLVE_DESIGNATIONS)].copy()
    other = all_env[~all_env["designation"].isin(DISSOLVE_DESIGNATIONS)].copy()
    statutory["site_key"] = statutory["name"].map(site_key)

    records = []
    for _, group in statutory.groupby("site_key", sort=False):
        geom = group.to_crs(CRS_BNG).geometry.union_all()
        if geom.is_empty:
            continue
        if geom.geom_type not in ("Polygon", "MultiPolygon"):
            geom = geom.buffer(0)
        designations = sorted(set(group["designation"]))
        records.append({
            "name": display_name(group["name"].unique()),
            "designation": ",".join(designations),
            "designation_name": ", ".join(sorted(set(group["designation_name"]))),
            "env_type": ",".join(designations),
            "geometry": geom,
        })

    dissolved = gpd.GeoDataFrame(records, crs=CRS_BNG).to_crs(CRS_WGS84)
    return gpd.GeoDataFrame(
        pd.concat([dissolved, other], ignore_index=True), crs=CRS_WGS84
    )


def polygonal_parts(geom):
    """Flatten a geometry into non-empty polygons."""
    if geom.geom_type == "Polygon":
        return [geom] if geom.area > 0 else []
    if geom.geom_type in ("MultiPolygon", "GeometryCollection"):
        parts = []
        for part in geom.geoms:
            parts.extend(polygonal_parts(part))
        return parts
    return []


def main():
    print("=== 05_constraints.py ===\n")

    # ── 1. Load corridor and compute its extent ────────────────────────────
    corridor = load_geojson(PROCESSED_DIR / "corridor.geojson")
    bounds = corridor.total_bounds  # [xmin, ymin, xmax, ymax]
    print(f"Corridor bounds: {bounds[0]:.3f},{bounds[1]:.3f} to {bounds[2]:.3f},{bounds[3]:.3f}")

    # Pre-compute corridor in BNG once (was recomputed every loop iteration)
    corridor_bng = to_bng(corridor)
    corridor_union = corridor_bng.union_all()

    all_conflicts = []

    # ── 2. Download each dataset ───────────────────────────────────────────
    for key, dataset in NE_DATASETS.items():
        buffer_km = dataset["buffer_km"]
        print(f"\n--- {dataset['name']} ({key}, {buffer_km:g} km) ---")

        # The buffer is part of the cache name: a 5 km SAC cache would
        # otherwise silently satisfy a later 15 km query.
        cache_path = NE_DIR / f"{key}_{buffer_km:g}km.geojson"

        if cache_path.exists():
            print(f"  Loading from cache: {cache_path.name}")
            gdf = load_geojson(cache_path)
        else:
            try:
                gdf = download_features_in_bbox(
                    dataset["url"], search_bbox(bounds, buffer_km),
                    dataset["name_field"]
                )
                if len(gdf) > 0:
                    gdf.to_file(cache_path, driver="GeoJSON")
                    print(f"  Cached to {cache_path.name}")
            except Exception as e:
                print(f"  ERROR downloading: {e}")
                gdf = gpd.GeoDataFrame(columns=["name", "geometry"], crs=CRS_WGS84)

        if len(gdf) == 0:
            print(f"  No features found")
            save_geojson(gdf, PROCESSED_DIR / f"env_{key}.geojson")
            continue

        clipped = clip_to_corridor(gdf, corridor, buffer_km=buffer_km)
        print(f"  {len(clipped)} features within {buffer_km:g} km of corridor")

        clipped["designation"] = key
        clipped["designation_name"] = dataset["name"]
        save_geojson(clipped, PROCESSED_DIR / f"env_{key}.geojson")

        # Check for direct corridor intersections (vectorized)
        clipped_bng = to_bng(clipped)
        conflicts = find_conflicts(clipped_bng, corridor_union, key, dataset["name"])
        all_conflicts.extend(conflicts)

    # ── 3. Save conflicts ─────────────────────────────────────────────────
    print(f"\n--- Corridor Conflicts ---")
    if all_conflicts:
        conflicts_gdf = gpd.GeoDataFrame(all_conflicts, crs=CRS_BNG)
        print(f"  {len(conflicts_gdf)} designations intersect the corridor:")
        for _, row in conflicts_gdf.iterrows():
            print(f"    {row['designation']}: {row['name']} ({row['overlap_ha']} ha)")
        save_geojson(conflicts_gdf, PROCESSED_DIR / "env_conflicts.geojson")
    else:
        empty = gpd.GeoDataFrame(
            columns=["name", "designation", "overlap_ha", "geometry"], crs=CRS_BNG
        )
        save_geojson(empty, PROCESSED_DIR / "env_conflicts.geojson")
        print("  No direct intersections found")

    # ── 4. Combined constraint layer for the frontend ─────────────────────
    # The map draws every designation from a single file, so concatenate the
    # per-dataset outputs and tag each feature with its designation.
    print(f"\n--- Combined constraint layer ---")
    combined = []
    for key in NE_DATASETS:
        path = PROCESSED_DIR / f"env_{key}.geojson"
        if not path.exists():
            continue
        gdf = load_geojson(path)
        if len(gdf) == 0:
            continue
        gdf = gdf.copy()
        gdf["env_type"] = key
        excluded = MAP_LAYER_EXCLUDE.get(key, set())
        if excluded:
            before = len(gdf)
            gdf = gdf[~gdf["name"].isin(excluded)]
            if before != len(gdf):
                print(f"  {key}: {before - len(gdf)} offshore feature(s) kept out of map layer")
        combined.append(gdf)
        print(f"  {key}: {len(gdf)} features")

    if combined:
        all_env = pd.concat(combined, ignore_index=True)
        all_env = dissolve_statutory_sites(all_env)
        keep = [c for c in ["name", "designation", "designation_name",
                            "env_type", "geometry"] if c in all_env.columns]
        all_env = gpd.GeoDataFrame(all_env[keep], crs=CRS_WGS84)
        save_geojson(all_env, PROCESSED_DIR / "env_constraints.geojson")

        # The map fills this union once and draws the per-site outlines from
        # env_constraints on top, so overlapping designations do not darken.
        fill_geom = all_env.to_crs(CRS_BNG).geometry.union_all()
        if not fill_geom.is_valid:
            fill_geom = make_valid(fill_geom)
        fill_geom = MultiPolygon(polygonal_parts(fill_geom))
        fill = gpd.GeoDataFrame(
            {"name": ["Protected sites"]}, geometry=[fill_geom], crs=CRS_BNG
        ).to_crs(CRS_WGS84)
        # Serialising a very large union can leave a sub-metre collapsed
        # component after reprojection. Repair it in WGS84, then drop slivers.
        geom = fill.geometry.iloc[0]
        if not geom.is_valid:
            geom = make_valid(geom)
        parts = [p for p in polygonal_parts(geom) if p.area > 1e-10]
        fill = gpd.GeoDataFrame(
            {"name": ["Protected sites"]}, geometry=[MultiPolygon(parts)],
            crs=CRS_WGS84,
        )
        save_geojson(fill, PROCESSED_DIR / "env_constraints_fill.geojson")
    else:
        empty = gpd.GeoDataFrame(
            columns=["name", "designation", "env_type", "geometry"],
            crs=CRS_WGS84,
        )
        save_geojson(empty, PROCESSED_DIR / "env_constraints.geojson")
        empty_fill = gpd.GeoDataFrame(
            {"name": ["Protected sites"]}, geometry=[], crs=CRS_WGS84
        )
        save_geojson(empty_fill, PROCESSED_DIR / "env_constraints_fill.geojson")

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
