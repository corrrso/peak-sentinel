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

The corridor is Peak Cluster's **November 2026 project boundary**, published for the consultation that opened on 12 November 2026. It runs the full route from Leasowe (Wirral coast) through Cheshire to the Peak District and Cauldon (Staffordshire), and covers about 35.6 km². It is the maximum area within which permanent infrastructure and temporary construction, access and mitigation works may be located, so it is wider than the permanent pipeline corridor alone.

The superseded **DEF1 phase 1 scoping boundary** (122.3 km², unchanged since the phase 1 consultation) remains in `data/manual/scoping_boundary_official.geojson` for provenance and comparison. It is no longer drawn on the map.

The corridor lives in `data/manual/corridor_aligned.geojson` (1 MultiPolygon feature). All downstream scripts derive their extent from that file. The November map also publishes eight AGIs, eleven BVSs and nine project sections, in `data/manual/agi_sites_official.geojson`, `data/manual/bvs_sites_official.geojson` and `data/manual/route_sections_official.geojson`. Construction compounds, laydown areas, access routes and trenchless working areas are in `data/manual/construction_official.geojson`, and the cultural-heritage designations are in `data/manual/cultural_heritage_official.geojson` and `data/manual/listed_buildings_official.geojson`. The construction and heritage inputs are clipped to a 3 km buffer around the project boundary. The September 2026 DEF1 to DEF2B change polygons are retained in `data/manual/def2b_changes.geojson` as historical provenance but are no longer part of the pipeline output.

### Pipeline steps

0. **`00_fetch_boundaries.py`** — Downloads the November 2026 project boundary, the DEF1 scoping boundary, the eight AGIs, eleven BVSs and nine sections from the `Peak_Cluster_Nov26_AGOL_Project_Info` FeatureServer, then the construction layers from `Peak_Cluster_Nov26_AGOL_Construction` and the heritage layers from `Peak_Cluster_Nov26_AGOL_Cultural_Heritage`, into `data/manual/`. The listed-buildings layer is paginated. Construction and heritage are clipped to 3 km around the boundary. Caches raw responses in `data/raw/peak_cluster/nov26/`. The project and construction services are shared through ArcGIS Online proxies and return 403 without the Experience Builder referer.
1. **`01_corridor.py`** — Dissolves the November boundary, creates 500m/1km/2km buffers, publishes the eight AGIs and eleven BVSs with their published footprints, and writes the nine consultation sections for the postcode index. The section polygons are no longer drawn on the map. It adds area fields to the construction and heritage polygons and a distance-to-boundary field to the listed buildings. It also removes the processed DEF1 and change layers from the superseded September map.
2. **`02_dem_sinks.py`** — Priority-flood sink filling on LIDAR DEM (downsampled to ~10m). Identifies depressions >1.5m deep and >500m² where CO2 could pool. Requires LIDAR tiles in `data/raw/dem/lidar_composite_1m/`. When they are absent it re-clips the committed `topo_sinks.geojson` to the current corridor buffer rather than re-running detection. Pass `--reclip` to use that path when only the project boundary has changed.
3. **`03_viewshed.py`** — Line-of-sight from the Coastal AGI's 10m vent stack within a 10km radius. The November 2026 proposal reduced the stack from 50m to a maximum of 10m, and the model uses that height.
3b. **`04_gas_network.py`** — Downloads the National Gas `Gas_Pipe` shapefile and clips the transmission network to 15 km around the project boundary. Pipes within 1 km of the boundary are also written as a separate layer (`gas_network_near.geojson`) so the map can highlight them.
4. **`05_constraints.py`** — Downloads SAC, SPA and Ramsar (15km), SSSI, NNR and LNR (5km), plus Ancient Woodland and National Park, from Natural England's ArcGIS REST API. Whole site boundaries are kept. Designations that describe the same site are dissolved into one polygon, and the frontend fills a single union behind the outlines so overlaps do not darken. Liverpool Bay SPA is held in `env_spa.geojson` but left out of the filled map layer because it covers 2,527 km² of open sea. Identifies direct intersections and concatenates everything into `env_constraints.geojson` for the frontend. Caches raw responses by designation and buffer in `data/raw/natural_england/`.
5. **`06_social.py`** — Schools from the Get Information About Schools establishment register (clipped to 2km). The old public `edubasealldata.csv` endpoint returns HTTP 500 now, so the script drives GIAS's generate-then-download flow instead. Postcode centroids via postcodes.io bulk reverse geocoding, batching 100 grid points per request; a per-point sweep needs tens of thousands of requests.
6. **`07_economic.py`** — HM Land Registry median prices per outcode, three depreciation scenarios (low -2%, central -8%, high -9% at 0m, decaying linearly to 0% at 2-3km). Outcodes: CH, L, CW, WA, SK, DE, ST. Caches per-outcode in `data/raw/economic/`. Pass `--offline` to use only cached prices and take the regional fallback for the outcodes the linked-data endpoint keeps timing out on.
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

Peak Cluster's current interactive map is an ArcGIS Experience at `https://experience.arcgis.com/experience/021e5a90c1dd49ce9c6232244777a282`, backed by web map `ac81371af9d5458c9e24f4040a5ad25a` ("Peak Cluster Interactive Map Nov26"). The layer data comes from the `Peak_Cluster_Nov26_AGOL_Project_Info` feature service:

    https://utility.arcgis.com/usrsvcs/servers/322065825b8145a08265876ebeecb622/rest/services/Peak_Cluster_Nov26_AGOL_Project_Info/FeatureServer

The service proxy needs `Referer: https://experience.arcgis.com/`; without it the REST endpoint returns 403. It has layers 127 (project boundary), 79 (DEF1), 128 (AGIs), 124 (BVSs) and 126 (sections), plus one polygon layer per AGI and the BVS polygons.

Construction data comes from the `Peak_Cluster_Nov26_AGOL_Construction` service at `https://utility.arcgis.com/usrsvcs/servers/f0f2c0fd94e946be95c1e4eda31de6f4/rest/services/Peak_Cluster_Nov26_AGOL_Construction/FeatureServer`. Cultural heritage comes from `https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services/Peak_Cluster_Nov26_AGOL_Cultural_Heritage/FeatureServer`.

The gas transmission network comes from National Gas's public network route map download at `https://www.nationalgas.com/our-businesses/network-route-maps` (`Gas_Pipe` shapefile). It is indicative data for land-use planning, not a substitute for Linesearch before works.

The September 2026 service still exists at `https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services/Peak_Cluster_Boundary_September_Update/FeatureServer`, but it is superseded. Its DEF1 boundary and change polygons are retained in `data/manual/` for provenance.

The earlier `Peak_Cluster_AGOL/FeatureServer` service is no longer public. It now returns `Token Required`, and it has dropped out of the org services directory, so it cannot be re-fetched. The data taken from it is preserved in `data/manual/`.

### LIDAR coverage

Current tiles cover BNG grid squares SJ18–SJ57 (Wirral through east Cheshire). The Peak District (SK grid squares around Buxton, Hope, Tunstead, Cauldon) is not covered. DEM-dependent scripts (02, 03) only produce full results where LIDAR exists, and `data/raw/` is gitignored, so a fresh clone has no LIDAR at all.

### Key data directories

- `data/manual/` — Official project boundary, AGI, BVS, section, construction and heritage GeoJSON (pipeline input)
- `data/raw/national_gas/` — Cached National Gas shapefile (gitignored)
- `data/raw/` — Cached API responses, LIDAR tiles, schools CSV (gitignored)
- `data/processed/` — Pipeline output GeoJSON/JSON (committed)
- `app/public/data/` — Frontend copies of processed data (committed)
- `data/processed/rupture_scenarios/` — Rupture contours and per-run reports (committed). Raw TWODEE output in `data/processed/rupture_runs/` is gitignored.

## What to re-poll

The November 2026 consultation published the AGI, BVS and section layers this project had been waiting for. The next scheduled stage is the phase 2 consultation in summer 2027, which will cover more detailed project design. Re-poll when it opens.

**Construction and cultural heritage.** The November map's construction compounds, laydown areas, access routes, trenchless working areas and cultural-heritage designations are now ingested as additional map layers. The environmental layers still come from Natural England rather than the map's own copies; switching them is the next useful comparison if the two sources diverge.

**Where to look.** In order of usefulness:

1. The org services directory. New layers may appear on the existing service rather than a new one: `https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services?f=json`
2. The interactive map's web map item, which is what the public actually sees. The November one is `ac81371af9d5458c9e24f4040a5ad25a`; the September one `9d28be0fb08b467f969c1ec4944c5750` is superseded. Fetch its `data?f=json` and inspect `operationalLayers`; a new layer shows up there before any documentation explains it.
3. `https://peakcluster.co.uk/news/` and the consultation document library at `https://peakcluster-consultation.co.uk/index.php?contentid=12`.

If a new service appears, add its layers to the matching dictionary in `00_fetch_boundaries.py` (`LAYERS`, `CONSTRUCTION_LAYERS` or `HERITAGE_LAYERS`) and re-run the pipeline from step 0. `00` caches by layer id under `data/raw/peak_cluster/nov26/`, with construction and heritage in their own subdirectories, so delete the relevant cache file to force a re-fetch.

**Known rough edges to fix when convenient.** The Land Registry linked-data endpoint times out often; 15 outcodes currently fall back to regional price averages, and `07_economic.py` will retry them on the next run because failures are no longer cached. LIDAR tiles are not committed, so a fresh clone must supply them for `02_dem_sinks.py` and `03_viewshed.py`; `02 --reclip` is the intended path when only the boundary changed.
