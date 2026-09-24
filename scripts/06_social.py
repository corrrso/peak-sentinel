"""
06_social.py — Download and process social receptor data.

Downloads the DfE establishment register (Get Information About Schools),
geocodes schools from their eastings and northings and clips them to the
corridor buffer. Also resolves postcode centroids near the corridor and across
the Wirral using postcodes.io bulk reverse geocoding.

Input:  data/processed/corridor.geojson
Output: data/processed/schools.geojson
        data/processed/postcodes.geojson
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import io
import re
import shutil
import time
import zipfile

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point, box
from shapely.prepared import prep

from scripts.utils import (
    load_geojson, save_geojson, to_bng, find_column,
    PROCESSED_DIR, RAW_DIR, CRS_WGS84, CRS_BNG,
)

SOCIAL_DIR = RAW_DIR / "social"
SOCIAL_DIR.mkdir(parents=True, exist_ok=True)

POSTCODES_IO_BULK = "https://api.postcodes.io/postcodes"
BULK_BATCH_SIZE = 100   # max geolocations per bulk request

# Get Information About Schools (the DfE establishment register).
GIAS_BASE = "https://get-information-schools.service.gov.uk"
GIAS_DOWNLOADS_URL = f"{GIAS_BASE}/Downloads"
GIAS_COLLATE_URL = f"{GIAS_BASE}/Downloads/Collate"
GIAS_EXTRACT_URL = f"{GIAS_BASE}/Downloads/Download/Extract"

# Grid spacing for corridor postcodes.io queries (~500m at UK latitudes)
CORRIDOR_LAT_STEP = 0.0045
CORRIDOR_LON_STEP = 0.0075
CORRIDOR_SEARCH_RADIUS_M = 2000   # max allowed by postcodes.io
CORRIDOR_SEARCH_LIMIT = 100       # max allowed by postcodes.io

# Wirral: tight grid (~150m) with small radius so we NEVER hit the 100 cap.
# Dense urban areas like Birkenhead/Wallasey have ~80 postcodes per km².
# A 350m radius circle covers ~0.38 km² → ~30 postcodes, well under 100.
WIRRAL_LAT_STEP = 0.00135
WIRRAL_LON_STEP = 0.00225
WIRRAL_SEARCH_RADIUS_M = 350
WIRRAL_SEARCH_LIMIT = 100

# Wirral peninsula bounding box (WGS84).
# The whole peninsula is affected by the Potential Coastal AGI Location terminal and pipeline
# landfall, so we fetch all postcodes here regardless of corridor distance.
WIRRAL_BBOX = box(-3.25, 53.27, -2.89, 53.45)  # (minx, miny, maxx, maxy)


def _form_block(html, action):
    """Return the markup of the form posting to `action`, or None."""
    match = re.search(
        rf'<form[^>]*action="{re.escape(action)}".*?</form>', html, re.S
    )
    return match.group(0) if match else None


def _input_values(html):
    """Collect name/value pairs from every input tag in `html`."""
    values = {}
    for tag in re.findall(r"<input[^>]*>", html):
        name = re.search(r'name="([^"]+)"', tag)
        value = re.search(r'value="([^"]*)"', tag)
        if name and value:
            values[name.group(1)] = value.group(1)
    return values


def download_schools():
    """Download the Get Information About Schools establishment extract.

    The old public edubase CSV endpoint now returns HTTP 500. GIAS serves the
    same extract through a short flow: start a generation job, poll the
    generated URL until the extract is ready, then POST its form to get a zip.
    """
    for f in sorted(SOCIAL_DIR.glob("edubase*.csv"), reverse=True):
        print(f"  Loading cached schools data: {f.name}")
        return pd.read_csv(f, encoding="latin-1", low_memory=False)

    cache = SOCIAL_DIR / "schools.csv"
    if cache.exists():
        print("  Loading cached schools data")
        return pd.read_csv(cache, encoding="latin-1", low_memory=False)

    print("  Requesting schools extract from Get Information About Schools...")
    session = requests.Session()
    session.headers["User-Agent"] = "peak-sentinel/1.0"

    page = session.get(GIAS_DOWNLOADS_URL, timeout=60)
    page.raise_for_status()

    collate_form = _form_block(page.text, "/Downloads/Collate")
    if collate_form is None:
        raise RuntimeError("GIAS downloads page has no /Downloads/Collate form")

    fields = _input_values(collate_form)
    # The per-file hidden inputs (tag, generated date) sit outside the collate
    # form but are still required. Take index 0 only: that is the all
    # establishment data extract, and forwarding every index makes GIAS build
    # a zip of unrelated governance and group extracts as well.
    for name, value in _input_values(page.text).items():
        if name.startswith("Downloads[0]."):
            fields[name] = value
    fields["Downloads[0].Selected"] = "true"
    fields["SearchType"] = "Latest"

    started = session.post(GIAS_COLLATE_URL, data=fields, timeout=120)
    started.raise_for_status()
    generated = re.search(r"/Downloads/Generated/[0-9a-f-]{36}", started.text)
    if not generated:
        raise RuntimeError(
            "GIAS did not return an extract URL; the downloads page layout "
            "may have changed"
        )
    generated_url = GIAS_BASE + generated.group(0)

    ready_html = None
    for _ in range(40):
        resp = session.get(generated_url, timeout=120)
        if "is ready" in resp.text:
            ready_html = resp.text
            break
        time.sleep(5)
    if ready_html is None:
        raise RuntimeError("GIAS extract did not become ready within 200s")

    extract_form = _form_block(ready_html, "/Downloads/Download/Extract")
    if extract_form is None:
        raise RuntimeError("GIAS ready page has no extract form")

    extract = session.post(
        GIAS_EXTRACT_URL, data=_input_values(extract_form), timeout=600
    )
    extract.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(extract.content)) as archive:
        members = archive.namelist()
        # The zip can hold several extracts (group links, governance records,
        # and so on). The establishment register is the edubasealldata one.
        establishment = [
            n for n in members
            if Path(n).name.lower().startswith("edubasealldata")
            and n.lower().endswith(".csv")
        ]
        if not establishment:
            raise RuntimeError(
                f"no establishment extract in GIAS zip; members were {members}"
            )
        member = establishment[0]
        target = SOCIAL_DIR / Path(member).name
        with archive.open(member) as src, open(target, "wb") as dst:
            shutil.copyfileobj(src, dst)

    print(f"  Cached {target.name}")
    return pd.read_csv(target, encoding="latin-1", low_memory=False)


def process_schools(schools_df, buffer_2km, corridor_union):
    """Filter schools to corridor buffer and compute distances."""
    easting_col = find_column(schools_df, "easting")
    northing_col = find_column(schools_df, "northing")
    name_col = find_column(schools_df, "establishmentname")
    status_col = find_column(schools_df, "statusname", "establishmentstatus (name)")
    type_col = find_column(schools_df, "typeofestablishment")
    phase_col = find_column(schools_df, "phaseofeducation")

    if not easting_col or not northing_col:
        print(f"  ERROR: Cannot find easting/northing columns")
        print(f"  Available columns: {list(schools_df.columns[:20])}")
        return gpd.GeoDataFrame(columns=["name", "geometry"], crs=CRS_WGS84)

    # Filter to rows with valid coordinates
    valid = schools_df[
        schools_df[easting_col].notna()
        & schools_df[northing_col].notna()
        & (schools_df[easting_col] > 0)
    ].copy()

    if status_col:
        valid = valid[valid[status_col].str.contains("Open", case=False, na=False)]

    print(f"  Open schools with coordinates: {len(valid)}")

    # Vectorized geometry creation
    geometry = gpd.points_from_xy(
        valid[easting_col].astype(float),
        valid[northing_col].astype(float),
    )
    schools_gdf = gpd.GeoDataFrame(valid, geometry=geometry, crs=CRS_BNG)

    # Filter to within 2km of corridor
    nearby = schools_gdf[schools_gdf.within(buffer_2km)].copy()
    print(f"  Schools within 2km of corridor: {len(nearby)}")

    # Vectorized distance computation
    nearby["distance_m"] = nearby.geometry.distance(corridor_union).round(0)

    # Build clean output
    out = gpd.GeoDataFrame({
        "name": nearby[name_col] if name_col else "Unknown",
        "type": nearby[type_col] if type_col else "",
        "phase": nearby[phase_col] if phase_col else "",
        "distance_m": nearby["distance_m"],
        "geometry": nearby.geometry,
    }, crs=CRS_BNG)

    return out


def build_grid_points(prepared_geom, bounds, lat_step, lon_step,
                      radius_m, limit):
    """Grid points inside prepared_geom, each carrying its own search radius.

    The radius and limit travel with the point because postcodes.io applies
    them per geolocation, which is what keeps dense urban areas under the
    100-result cap.
    """
    points = []
    lat = bounds[1]
    while lat <= bounds[3]:
        lon = bounds[0]
        while lon <= bounds[2]:
            if prepared_geom.contains(Point(lon, lat)):
                points.append((round(lon, 5), round(lat, 5), radius_m, limit))
            lon += lon_step
        lat += lat_step
    return points


def bulk_reverse_geocode(points, label):
    """Resolve many grid points to postcodes in one batched sweep.

    postcodes.io caps reverse geocoding at 100 geolocations per request, so
    the grid goes out in batches. Doing this one point at a time needs tens
    of thousands of requests; batched it is a few hundred.
    """
    records = []
    seen = set()

    def collect(payload):
        resp = requests.post(POSTCODES_IO_BULK, json=payload, timeout=60)
        if resp.status_code == 429:
            raise requests.HTTPError("rate limited", response=resp)
        resp.raise_for_status()
        for item in resp.json().get("result") or []:
            for r in item.get("result") or []:
                pc = r.get("postcode")
                if not pc or pc in seen:
                    continue
                seen.add(pc)
                records.append({
                    "postcode": pc,
                    "lat": r.get("latitude"),
                    "lon": r.get("longitude"),
                    "easting": r.get("eastings", 0) or 0,
                    "northing": r.get("northings", 0) or 0,
                })

    n_batches = (len(points) + BULK_BATCH_SIZE - 1) // BULK_BATCH_SIZE
    print(f"  {len(points)} grid points -> {n_batches} batched requests")

    failed = 0
    for i in range(0, len(points), BULK_BATCH_SIZE):
        batch = points[i:i + BULK_BATCH_SIZE]
        payload = {"geolocations": [
            {"longitude": lon, "latitude": lat, "limit": limit, "radius": radius}
            for (lon, lat, radius, limit) in batch
        ]}

        for attempt in range(5):
            try:
                collect(payload)
                break
            except Exception as e:
                if attempt == 4:
                    failed += 1
                    print(f"    batch at {i} failed after retries: {e}")
                else:
                    time.sleep(2 ** attempt)

        done = min(i + BULK_BATCH_SIZE, len(points))
        if (i // BULK_BATCH_SIZE) % 20 == 0 or done == len(points):
            print(f"    {label}: {done}/{len(points)} points, "
                  f"{len(records)} postcodes")

    if failed:
        print(f"  WARNING: {failed} batch(es) failed; results are incomplete")

    return records


def main():
    print("=== 06_social.py ===\n")

    # ── 1. Load corridor ──────────────────────────────────────────────────
    corridor = load_geojson(PROCESSED_DIR / "corridor.geojson")
    corridor_bng = to_bng(corridor)
    corridor_union = corridor_bng.union_all()

    buffer_2km = corridor_union.buffer(2000)

    # ── 2. Schools ────────────────────────────────────────────────────────
    print("--- Schools ---")
    try:
        schools_df = download_schools()
        print(f"  Total schools in England: {len(schools_df)}")
        out = process_schools(schools_df, buffer_2km, corridor_union)
        save_geojson(out, PROCESSED_DIR / "schools.geojson")

    except Exception as e:
        print(f"  ERROR: {e}")
        save_geojson(
            gpd.GeoDataFrame(columns=["name", "geometry"], crs=CRS_WGS84),
            PROCESSED_DIR / "schools.geojson",
        )

    # ── 3. Postcode centroids ─────────────────────────────────────────────
    print("\n--- Postcode Centroids ---")
    postcode_cache = SOCIAL_DIR / "postcodes_corridor.csv"

    if postcode_cache.exists():
        print("  Loading cached postcode data")
        pc_df = pd.read_csv(postcode_cache)
    else:
        # ── Pass 1: Wirral dense sweep ────────────────────────────────────
        # Tight grid with small radius so we never hit the 100-result cap
        # in dense urban areas (Birkenhead, Wallasey, etc.)
        print("  Pass 1: Wirral dense sweep (150m grid, 350m radius)...")
        wb = WIRRAL_BBOX.bounds
        print(f"  Wirral bounds: {wb[0]:.3f},{wb[1]:.3f} to {wb[2]:.3f},{wb[3]:.3f}")
        wirral_points = build_grid_points(
            prep(WIRRAL_BBOX), wb,
            WIRRAL_LAT_STEP, WIRRAL_LON_STEP,
            WIRRAL_SEARCH_RADIUS_M, WIRRAL_SEARCH_LIMIT,
        )
        print(f"  Wirral grid points: {len(wirral_points)}")
        pc_records = bulk_reverse_geocode(wirral_points, "Wirral")

        # ── Pass 2: Corridor sweep (outside Wirral) ───────────────────────
        print("\n  Pass 2: Corridor sweep (500m grid, 2km radius)...")
        corridor_wgs_buf = corridor.union_all().buffer(0.03)
        # Exclude Wirral area (already covered densely above)
        corridor_only = corridor_wgs_buf.difference(WIRRAL_BBOX)
        cb = corridor_only.bounds
        print(f"  Corridor bounds: {cb[0]:.3f},{cb[1]:.3f} to {cb[2]:.3f},{cb[3]:.3f}")
        corridor_points = build_grid_points(
            prep(corridor_only), cb,
            CORRIDOR_LAT_STEP, CORRIDOR_LON_STEP,
            CORRIDOR_SEARCH_RADIUS_M, CORRIDOR_SEARCH_LIMIT,
        )
        print(f"  Corridor grid points: {len(corridor_points)}")
        pc_records.extend(bulk_reverse_geocode(corridor_points, "Corridor"))

        pc_df = pd.DataFrame(pc_records).drop_duplicates(subset=["postcode"])
        print(f"\n  Total unique postcodes found: {len(pc_df)}")

        if len(pc_df) > 0:
            pc_df.to_csv(postcode_cache, index=False)
            print(f"  Cached to {postcode_cache.name}")

    if len(pc_df) > 0:
        valid_pc = pc_df[pc_df["easting"] > 0].copy()

        if len(valid_pc) > 0:
            # Vectorized geometry creation
            geometry = gpd.points_from_xy(
                valid_pc["easting"].astype(float),
                valid_pc["northing"].astype(float),
            )
            pc_gdf = gpd.GeoDataFrame(valid_pc, geometry=geometry, crs=CRS_BNG)

            # Vectorized distance computation
            pc_gdf["distance_m"] = pc_gdf.geometry.distance(corridor_union).round(0)

            # Keep postcodes within 2km of corridor OR anywhere on the Wirral
            wirral_bng = gpd.GeoDataFrame(
                geometry=[WIRRAL_BBOX], crs=CRS_WGS84,
            ).to_crs(CRS_BNG).union_all()
            in_corridor = pc_gdf["distance_m"] <= 2000
            in_wirral = pc_gdf.within(wirral_bng)
            out_pc = pc_gdf[in_corridor | in_wirral][
                ["postcode", "lat", "lon", "distance_m", "geometry"]
            ].copy()

            n_wirral_only = int((in_wirral & ~in_corridor).sum())
            print(f"  Postcodes within 2km of corridor: {int(in_corridor.sum())}")
            print(f"  Additional Wirral postcodes: {n_wirral_only}")
            print(f"  Total postcodes: {len(out_pc)}")
            save_geojson(out_pc, PROCESSED_DIR / "postcodes.geojson")
        else:
            print("  No valid postcode coordinates")
    else:
        print("  No postcodes found")

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
