# Peak Sentinel

An interactive map showing how the proposed Peak Cluster CO2 pipeline affects residents across Wirral, Cheshire, and the Peak District. Enter a postcode to see distance from the pipeline, estimated property impact, nearby environmental designations, and schools in the area.

The map uses Peak Cluster's **updated project boundary (DEF2B)**, published in September 2026. The superseded phase 1 scoping boundary (DEF1) and the 13 places where the route changed between the two are shown as separate layers. The UI labels these three "New pipeline path", "Old pipeline path" and "Route Changes".

Imspired by [Action Against CCS](https://actionagainstccs.com).

## What's in the app

- **Interactive map** with toggleable layers: the new pipeline path, the old (much wider) phase 1 path, the route changes between them, buffer zones, protected sites (SSSI/SAC/Ancient Woodland), viewshed from the proposed 50m Coastal AGI vent stack, topographic sinks where CO2 would pool, schools, and per-postcode property impact.
- **Postcode lookup** that shows a risk card with distance to pipeline, nearest AGI, depreciation estimates (with methodology and academic sources), and nearby sensitive sites.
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
| Pipeline corridor, boundaries, changes | [Peak Cluster FeatureServer, September 2026 update](https://services-eu1.arcgis.com/vvroVTbi2vf6btcj/arcgis/rest/services/Peak_Cluster_Boundary_September_Update/FeatureServer) via their [interactive map](https://peakcluster-consultation.co.uk/index.php?contentid=4) |
| AGI positions                          | [Planning Inspectorate EIA Scoping Report (EN0710001)](https://national-infrastructure-consenting.planninginspectorate.gov.uk/projects/EN0710001/documents) phase 1 facilities                                                                |
| SSSI, SAC, Ancient Woodland            | [Natural England Open Data](https://naturalengland-defra.opendata.arcgis.com/)                                                                                                                                       |
| Schools                                | [DfE Get Information About Schools](https://get-information-schools.service.gov.uk/)                                                                                                                                 |
| Property prices                        | [HM Land Registry Price Paid Data](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads) (2023-2025 median by outcode)                                                                     |
| Postcode centroids                     | [postcodes.io](https://postcodes.io/)                                                                                                                                                                                |
| Topographic sinks, viewshed            | [Environment Agency LIDAR Composite DTM 1m](https://environment.data.gov.uk/survey)                                                                                                                                  |
| Basemap                                | [OpenStreetMap](https://www.openstreetmap.org/copyright) via [CARTO](https://carto.com/attributions)                                                                                                                 |

AGI positions are the phase 1 search areas, because the September 2026 update excludes AGI locations. The North Feeder AGI has been removed from the project and is not shown. Peak Cluster is due to consult on AGI and block valve station locations in November 2026 (Staffordshire, Derbyshire, Cheshire) and January 2027 (Wirral).

Depreciation estimates are illustrative. They're based on peer-reviewed studies of natural gas and fuel pipeline proximity effects on property values. No equivalent study exists for CO2 pipelines. Full methodology is shown in the app.

## Tech

Next.js 16 with static export, React 19, MapLibre GL, Tailwind CSS 4.

Data pipeline: Python with GeoPandas, Rasterio, and Shapely.
