# Peak Sentinel

An interactive map showing how the proposed Peak Cluster CO2 pipeline affects residents across Wirral, Cheshire, and the Peak District. Enter a postcode to see distance from the project boundary, estimated property impact, nearby environmental designations, and schools in the area.

The map uses Peak Cluster's **November 2026 project boundary**, published for the current consultation. It includes the eight AGIs and eleven block valve stations published with it. The superseded phase 1 scoping boundary and the September 2026 change polygons are no longer drawn.

Imspired by [Action Against CCS](https://actionagainstccs.com).

## What's in the app

- **Interactive map** with toggleable layers: the current project boundary, construction compounds and access areas, the National Gas transmission network with pipes within 1 km of the boundary highlighted, buffer zones, protected sites (SAC, SPA, Ramsar, SSSI, NNR, LNR, ancient woodland and the national park), cultural heritage (scheduled monuments, conservation areas, registered battlefields and parks, and listed buildings), viewshed from the proposed 10m Coastal AGI vent stack, topographic sinks where CO2 would pool, schools, and per-postcode property impact. AGIs and block valve stations have their own toggle and start on.
- **Property clustering** groups postcodes into cluster circles when the map is zoomed out. Clicking a cluster zooms in until the individual postcodes appear.
- **Default view** starts with the project boundary, AGIs and BVSs, construction areas and property values. Every other layer is off until switched on. The layers enabled by default sit at the top of the list, and toggling a layer does not reorder it.
- **Postcode lookup** that shows a risk card with distance to project boundary, nearest AGI, depreciation estimates (with methodology and academic sources), and nearby sensitive sites.
- **Evidence page** documenting CO2 pipeline physics, the Planning Inspectorate's 29 disagreements with the applicant's scoping approach, webinar transcripts, the global CCS track record (10 of 13 flagship projects failed or underperformed), and real incidents (Satartia 2020, Sulphur LA 2024).
- **Objection letter generator** that produces a personalised letter based on the risks to a given postcode.

## Project structure

```
app/                  Next.js frontend (static export)
scripts/              Python pipeline that processes raw data into GeoJSON
data/raw/             Raw source data (LIDAR DEMs, Land Registry, schools CSV, Natural England shapefiles)
docs/originalPdfs/    Official project documents from PINS and Peak Cluster
```

`data/raw/` and `docs/originalPdfs/` are gitignored because they're large. The processed GeoJSON files in `app/public/data/` are committed and are what the frontend reads.

## Running locally

### Frontend

```bash
cd app
npm install
npm run dev
```

Opens at `http://localhost:3000`.

### Data pipeline

The numbered scripts in `scripts/` regenerate the GeoJSON files from raw sources. You only need these if you're updating the underlying data.

```bash
cd scripts
pip install -r requirements.txt
python 00_fetch_boundaries.py
python 01_corridor.py
python 02_dem_sinks.py
# ... etc
```

Scripts expect raw data in `data/raw/`. See each script's header for specific input files. `00_fetch_boundaries.py` is the only step that needs Peak Cluster's ArcGIS service; everything after it reads `data/manual/`.

## Data sources

| Layer                                  | Source                                                                                                                                                                                                              |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project boundary, AGIs and BVSs | [Peak Cluster Interactive Map Nov26](https://experience.arcgis.com/experience/021e5a90c1dd49ce9c6232244777a282), backed by the `Peak_Cluster_Nov26_AGOL_Project_Info` feature service |
| AGI and BVS positions                  | Published in Peak Cluster's November 2026 consultation                                                                                                                                |
| Construction compounds and access areas | [Peak Cluster Interactive Map Nov26](https://experience.arcgis.com/experience/021e5a90c1dd49ce9c6232244777a282), `Peak_Cluster_Nov26_AGOL_Construction` feature service |
| Cultural heritage                      | [Peak Cluster Interactive Map Nov26](https://experience.arcgis.com/experience/021e5a90c1dd49ce9c6232244777a282), `Peak_Cluster_Nov26_AGOL_Cultural_Heritage` feature service |
| Gas transmission network               | [National Gas network route maps](https://www.nationalgas.com/our-businesses/network-route-maps), `Gas_Pipe` shapefile (June 2026) |
| SAC, SPA, Ramsar, SSSI, NNR, LNR, Ancient Woodland | [Natural England Open Data](https://naturalengland-defra.opendata.arcgis.com/)                                                                                                                                       |
| Schools                                | [DfE Get Information About Schools](https://get-information-schools.service.gov.uk/)                                                                                                                                 |
| Property prices                        | [HM Land Registry Price Paid Data](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads) (2023-2025 median by outcode)                                                                     |
| Postcode centroids                     | [postcodes.io](https://postcodes.io/)                                                                                                                                                                                |
| Topographic sinks, viewshed            | [Environment Agency LIDAR Composite DTM 1m](https://environment.data.gov.uk/survey)                                                                                                                                  |
| Basemap                                | [OpenStreetMap](https://www.openstreetmap.org/copyright) via [CARTO](https://carto.com/attributions)                                                                                                                 |

The November 2026 consultation publishes the AGI and block valve station positions for the first time. The Coastal AGI is now a smaller site of about 80m x 80m, and its proposed vent stack has been reduced from 50m to a maximum of 10m. The viewshed layer models that 10m stack. The boundary includes temporary construction compounds and access roads, so it is wider than the permanent pipeline corridor alone.

Construction and cultural-heritage features are clipped to a 3 km buffer around the project boundary. The heritage layers are published as dissolved designation areas, not individual named sites; listed buildings remain individual points because the source supplies them that way.

Depreciation estimates are illustrative. They're based on peer-reviewed studies of natural gas and fuel pipeline proximity effects on property values. No equivalent study exists for CO2 pipelines. Full methodology is shown in the app.

## Rupture simulations

The rupture chain models CO2 dispersion after a full-bore or puncture pipeline failure near Arrowe Park Hospital and Greasby. It sits outside the numbered data pipeline: it needs a locally built TWODEE binary and LIDAR tiles, so its results are committed and regenerated only when the physics changes. For a plain-English summary of how it works and the formula we corrected, see `docs/rupture-simulation-explained.md`. For the technical record, read `docs/rupture-simulation-status.md` and `docs/twodee-configuration.md` before touching this code; the second records every TWODEE input we set and cross-checks it against the manual and the Fortran source.

The dispersion solver is TWODEE-2.3, a peer-reviewed shallow-layer dense-gas model, driven by a gas-phase blowdown source term in `scripts/rupture_lib/blowdown.py`. Scripts 10 to 12 build the source term, run TWODEE per scenario, and publish contours to the frontend. The map can render the cloud and the picker is implemented; the layer is enabled for local testing and should be re-hidden before any public deploy. The numbers are not cleared for publication.

### What is verified

TWODEE-2.3 builds and runs cleanly, and its input and output formats have been checked against the Fortran source rather than the manual's prose, which is stale in several places. The NUMERIC block uses the manual's defaults, the wind and source file formats match the code, the area-source units conserve mass, and `CM_0150CM` is a running per-cell maximum in vol%. All 47 tests pass, including two physics invariants run against the real binary.

### What is not settled

- The source term in `blowdown.py` decides how fast the pipe empties, and it needs expert review before publication. The friction-limited model empties the segment in about 40 minutes; Satartia's 4 hours does not contradict this because that line was dense phase at ten times the density, and dense-phase blowdown is throttled by flashing. The direction of the remaining bias is not settled.
- The crater is modelled as a 20 m source patch, which is the smallest of the sizes swept: 50 to 200 m give a 4% footprint 2.3 to 3.0 times larger. A real rupture crater is unlikely to be that small, so the committed footprints sit at the low end of the crater-size range.
- `AVERAGED_TEMPERATURE` was previously set to the release temperature (-49.4 C) instead of the ambient 10 C, which moved the footprint by about 13%. This is now fixed and the matrix regenerated.
- `scripts/10_rupture_source.py` still emits the superseded orifice source term (about 10,000 kg/s peak), while the committed scenario results use the friction-limited model (about 1,000 kg/s peak). Re-running it writes stale numbers.
- `scripts/11_rupture_dispersion.py` defaults to `--source-model orifice`. Always pass `--source-model friction` to match the committed matrix.
- The weather cases (`d5`, `f2`, `sw4`) are checked against ERA5 hourly wind and NOAA surface-observation stability for the Wirral, in `docs/wind-climatology.md`. They stand up: 5 m/s is the median speed, W and SW are the top directions, neutral D is 42% of hours, and stable E+F is 19%.

### How to run

```bash
# Build TWODEE (needs gfortran plus netcdf-fortran; on macOS: brew install gcc netcdf-fortran)
bash scripts/setup_twodee.sh
export TWODEE_BIN=$PWD/third_party/twodee-2.3/src/twodee

# LIDAR tiles must exist in data/raw/dem/lidar_composite_1m/ (gitignored)
python3 scripts/11_rupture_dispersion.py --scenario greasby --mode fbr --weather f2 --source-model friction
python3 scripts/12_rupture_publish.py
```

Arrowe Park takes a few minutes per run, Greasby about ten.

## Tech

Next.js 16 with static export, React 19, MapLibre GL, Tailwind CSS 4.

Data pipeline: Python with GeoPandas, Rasterio, and Shapely.
