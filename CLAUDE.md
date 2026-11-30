@app/CLAUDE.md

## Writing style

All prose written for this project (README, comments, UI copy, commit messages) must follow these rules:

- No "phrase 1 — phrase 2" as a heading or tagline pattern. Use real punctuation and complete sentences.
- No "it's not X, it's Y" constructions.
- No excessive verbosity. Be precise and get to the point.
- No gratuitous triplets ("XXX, YYY, and ZZZ") unless three items genuinely need listing.
- Write like a human who cares about the subject, not like a press release.

## Data pipeline

The Python pipeline in `scripts/` transforms raw geospatial data into GeoJSON + JSON files for the frontend. Scripts are numbered and must run in order.

### Current geographic scope

The corridor is Peak Cluster's **DEF2B updated project boundary**, published in September 2026. It runs the full route from Leasowe (Wirral coast) through Cheshire to the Peak District and Cauldon (Staffordshire), and covers the permanent elements of the project: about 29.7 km² in a corridor roughly 100m wide.

The superseded **DEF1 phase 1 scoping boundary** (122.3 km², unchanged since the phase 1 consultation) is kept as a reference layer. It is much wider because it also covers land needed temporarily for construction, access roads and compounds, and the phase 1 AGI search areas.

The corridor lives in `data/manual/corridor_aligned.geojson` (1 MultiPolygon feature). All downstream scripts derive their extent from that file. DEF1 is in `data/manual/scoping_boundary_official.geojson`, and the 13 DEF1 to DEF2B change polygons are in `data/manual/def2b_changes.geojson`.

The September 2026 update publishes **no AGI search areas and no project sections**. AGI locations were explicitly excluded from DEF2B and go to consultation in November 2026 (Staffordshire, Derbyshire and Cheshire) and January 2027 (Wirral), so the AGI list still holds the phase 1 positions. The one AGI change is a removal: the North Feeder AGI went with its search area, and the connection point moved back to the Tunstead AGI. The ten route sections in `data/manual/route_sections_official.geojson` are phase 1 artefacts with no DEF2B replacement, and sections 1, 2 and 3 are defined by the removed North Feeder AGI.

### Pipeline steps

0. **`00_fetch_boundaries.py`** — Downloads the DEF1 scoping boundary, the DEF2B updated project boundary and the DEF1 to DEF2B change polygons from Peak Cluster's September 2026 FeatureServer into `data/manual/`. Caches raw responses in `data/raw/peak_cluster/`.
1. **`01_corridor.py`** — Dissolves the DEF2B corridor, creates 500m/1km/2km buffers, emits 9 AGI sites and estimated BVS positions at ~16km intervals. Carries the DEF1 boundary and the change polygons through as frontend layers and labels the ten phase 1 route sections.
2. **`02_dem_sinks.py`** — Priority-flood sink filling on LIDAR DEM (downsampled to ~10m). Identifies depressions >1.5m deep and >500m² where CO2 could pool. Requires LIDAR tiles in `data/raw/dem/lidar_composite_1m/`. When they are absent it re-clips the committed `topo_sinks.geojson` to the current corridor buffer rather than re-running detection.
3. **`03_viewshed.py`** — Line-of-sight from Coastal AGI 50m vent stack within 10km radius. Currently only analyses the Coastal AGI, whose position is unchanged by the September 2026 update.
4. **`05_constraints.py`** — Downloads SAC, SPA and Ramsar (15km), SSSI, NNR and LNR (5km), plus Ancient Woodland and National Park, from Natural England's ArcGIS REST API. Whole site boundaries are kept. Designations that describe the same site are dissolved into one polygon, and the frontend fills a single union behind the outlines so overlaps do not darken. Liverpool Bay SPA is held in `env_spa.geojson` but left out of the filled map layer because it covers 2,527 km² of open sea. Identifies direct intersections and concatenates everything into `env_constraints.geojson` for the frontend. Caches raw responses by designation and buffer in `data/raw/natural_england/`.
5. **`06_social.py`** — Schools from the Get Information About Schools establishment register (clipped to 2km). The old public `edubasealldata.csv` endpoint returns HTTP 500 now, so the script drives GIAS's generate-then-download flow instead. Postcode centroids via postcodes.io bulk reverse geocoding, batching 100 grid points per request; a per-point sweep needs tens of thousands of requests.
6. **`07_economic.py`** — HM Land Registry median prices per outcode, three depreciation scenarios (low -2%, central -8%, high -9% at 0m, decaying linearly to 0% at 2-3km). Outcodes: CH, L, CW, WA, SK, DE, ST. Caches per-outcode in `data/raw/economic/`.
7. **`08_postcode_index.py`** — Aggregates all layers into a per-postcode JSON lookup (`postcode_index.json`) used by the frontend for instant risk cards.
8. **`09_objections.py`** — Generates objection letter templates and Planning Inspectorate scoping paragraph references.
9. **`13_publish_frontend.py`** — Mirrors every top-level GeoJSON and JSON file from `data/processed/` into `app/public/data/` and deletes frontend copies the pipeline no longer produces. Run it last; the frontend reads only `app/public/data/`.

### Rupture dispersion (separate chain)

Scripts 10–12 model CO2 dispersion after a pipeline failure. They do not run as part of the numbered pipeline above: they need a locally built TWODEE binary and take minutes per scenario, so results are committed and regenerated only when the physics changes.

10. **`10_rupture_source.py`** — Friction-limited blowdown source term from `data/manual/pipeline_parameters.json`. Raises `GasPhaseError` above ~44 barg, where CO2 is no longer gas at the assumed 10 °C.
11. **`11_rupture_dispersion.py`** — Runs TWODEE per scenario (site, release mode, weather), converts NetCDF output to 4%/7%/10% contour GeoJSON. Needs `TWODEE_BIN` and LIDAR tiles.
12. **`12_rupture_publish.py`** — Copies scenario GeoJSON to `app/public/data/rupture/` and writes `manifest.json`, which drives the frontend picker.

Read `docs/rupture-simulation-status.md` before touching any of this. The numbers are not cleared for publication: `scripts/rupture_lib/blowdown.py` still needs expert review, and the model empties the line faster than Satartia's measured release, so current footprints are likely upper bounds.

### Corridor data source

Peak Cluster's ArcGIS FeatureServer, found via their consultation site (`peakcluster-consultation.co.uk`). The interactive map is an ArcGIS Experience at `https://experience.arcgis.com/experience/7bc553666f0b456b9e1ce3cbf86b0ea0`, backed by web map `9d28be0fb08b467f969c1ec4944c5750` ("Peak Cluster Interactive Map September Update").

    https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services/Peak_Cluster_Boundary_September_Update/FeatureServer

The service has exactly four layers, all polygon: 0 (phase 1 scoping boundary, DEF1), 10 (updated project boundary, DEF2B), 11 (both together), 15 (DEF1 to DEF2B changes, 13 polygons with a change narrative). There is no sections layer and no AGI layer.

The earlier `Peak_Cluster_AGOL/FeatureServer` service is no longer public. It now returns `Token Required`, and it has dropped out of the org services directory, so it cannot be re-fetched. The data taken from it is preserved in `data/manual/`.

### LIDAR coverage

Current tiles cover BNG grid squares SJ18–SJ57 (Wirral through east Cheshire). The Peak District (SK grid squares around Buxton, Hope, Tunstead, Cauldon) is not covered. DEM-dependent scripts (02, 03) only produce full results where LIDAR exists, and `data/raw/` is gitignored, so a fresh clone has no LIDAR at all.

### Key data directories

- `data/manual/` — Official corridor GeoJSON and route sections (pipeline input)
- `data/raw/` — Cached API responses, LIDAR tiles, schools CSV (gitignored)
- `data/processed/` — Pipeline output GeoJSON/JSON (committed)
- `app/public/data/` — Frontend copies of processed data (committed)
- `data/processed/rupture_scenarios/` — Rupture contours and per-run reports (committed). Raw TWODEE output in `data/processed/rupture_runs/` is gitignored.

## What to re-poll

The September 2026 update deliberately left two things out. Both are promised for
later, so the AGI layer this project actually wants is still unpublished.

**AGI and block valve station locations.** Peak Cluster removed the North Feeder
AGI in September 2026 and deferred every other AGI location. Consultations are
scheduled for November 2026 (Staffordshire, Derbyshire, Cheshire) and January
2027 (Wirral), with full phase 2 consultation in summer 2027. When they land,
the pipeline needs:

- The new AGI positions replacing `AGI_SITES` in `01_corridor.py`, and a check of
  whether the 15m/50m heights and footprints still hold.
- The first real BVS locations. `bvs_sites.geojson` is currently a rough estimate
  on a 16km interval and is not drawn on the map.
- Removal of the `stale_note` on route sections 1 to 3, which exist only because
  the North Feeder AGI was still proposed when they were published.

**Where to look.** In order of usefulness:

1. The org services directory. New layers may appear on the existing service
   rather than a new one: `https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services?f=json`
2. The interactive map's web map item, which is what the public actually sees.
   The September one is `9d28be0fb08b467f969c1ec4944c5750`. Fetch its `data?f=json`
   and inspect `operationalLayers`; a new layer shows up there before any
   documentation explains it.
3. `https://peakcluster.co.uk/news/` and the consultation document library at
   `https://peakcluster-consultation.co.uk/index.php?contentid=12`.

If a new service appears, add its layers to `LAYERS` in `00_fetch_boundaries.py`
and re-run the pipeline from step 0. `00` caches by layer id under
`data/raw/peak_cluster/`, so delete the relevant cache file to force a re-fetch.

**Known rough edges to fix when convenient.** The Land Registry linked-data
endpoint times out often; 15 outcodes currently fall back to regional price
averages, and `07_economic.py` will retry them on the next run because failures
are no longer cached. LIDAR tiles are missing entirely, so `02_dem_sinks.py` can
only re-clip and `03_viewshed.py` cannot re-run; the Peak District is uncovered
even when they are present.
