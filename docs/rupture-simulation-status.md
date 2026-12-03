# Rupture simulation: status

We model what happens if the Peak Cluster CO2 pipeline breaks near Arrowe
Park Hospital or Greasby. The plain-English version is in
`rupture-simulation-explained.md`; every TWODEE input we set is in
`twodee-configuration.md`. This file is the working record.

## We are estimating, because Peak Cluster has not published every number

How big the cloud gets depends mostly on how much gas the pipe holds and how
fast it escapes. Peak Cluster published the operating pressure in November
2026 (40 barg), which replaced our 35 barg guess, and the same map publishes
the AGI and BVS positions, so the isolated section length now comes from that
geometry rather than a blanket spacing. The one number still ours is the
crater size:

- rupture crater size, 20 m.

The release rate is also our own estimate and has not been checked by an
independent engineer. So every figure below is a range, not a measurement.

## Results (4% footprint)

All runs use the friction-limited source term and the corrected ambient
temperature.

| Scenario | Weather / mode | 4% km² | Reach |
|---|---|---|---|
| Arrowe Park | neutral 5 m/s | 0.72 | 2.0 km |
| Arrowe Park | stable 2 m/s | 1.67 | 2.3 km |
| Arrowe Park | south-westerly 4 m/s | 1.25 | 2.7 km |
| Arrowe Park | 100 mm puncture, neutral | 0.042 | 1.1 km |
| Greasby | neutral 5 m/s | 0.91 | 3.9 km |
| Greasby | stable 2 m/s | 1.42 | 4.1 km |
| Greasby | south-westerly 4 m/s | 1.39 | 4.9 km |
| Greasby | 100 mm puncture, neutral | 0.035 | 0.3 km |

The full set of GeoJSON and reports is in `data/processed/rupture_scenarios/`.

Sweep the assumptions and the honest range for Greasby in stable wind is
about 0.45 to 2.65 km²: pressure alone gives 0.45 (20 barg) to 2.02 (43 barg),
and crater size gives 0.89 (20 m) to 2.65 (100 m). Quote the range.

One flag worth raising in consultation: CO2 saturates near 44 barg at 10 °C,
so the top of our assumed pressure range is the edge of the gas phase. If the
line really runs there, it is either warmer than we assumed or dense phase.

## Things we got wrong and fixed

- **Ambient temperature.** TWODEE scales the air and gas densities from one
  temperature, and that has to be the ambient 10 °C. We had been passing the
  cold release temperature (-49 °C), which shifted the footprints. Fixed and
  the matrix re-run.
- **Source units.** The source file used `KG_SEC`, which TWODEE reads as a
  point source and silently drops gas from. Switched to `KG_M2_SEC`, which
  spreads the release over the crater and keeps the mass.
- **Source model.** The first version treated the pipe like an open hole
  (10,000 kg/s, drained in minutes). Friction over the 8 km flow path cuts that
  to about 1,000 kg/s and about 40 minutes. The friction model is what we use.

## Still open

- **Expert review of `blowdown.py`.** This gates publication. It decides how
  fast the pipe empties, and it is our own estimate.
- **Thorney Island benchmark.** Usable, but someone has to digitise the
  concentration time series from the scanned reports.
- Minor: the contours are offset half a cell (5-10 m), and
  `10_rupture_source.py` still writes the old orifice term, so trust the
  reports, not that file.

Meteorology, the toxicological basis and the benchmark assessment are done and
documented in `wind-climatology.md`, `toxicology.md` and
`validation-benchmarks.md`.

## How to re-run

```bash
git checkout cursor/rupture-sim-feasibility-870f
pip install -r scripts/requirements.txt
# Linux: sudo apt-get install -y gfortran libnetcdff-dev
# macOS: brew install gcc netcdf-fortran
bash scripts/setup_twodee.sh
export TWODEE_BIN=$PWD/third_party/twodee-2.3/src/twodee

# LIDAR zips are in data/Lidar/. Extract the Wirral tiles into the gitignored
# data/raw/dem/lidar_composite_1m/ (SJ28sw/se/nw/ne plus SJ29sw for Greasby).

python3 scripts/11_rupture_dispersion.py --scenario greasby --mode fbr --weather f2 \
  --source-model friction --sim-s 7200
python3 scripts/12_rupture_publish.py
```

Always pass `--source-model friction`; the CLI still defaults to `orifice`.
Arrowe Park needs `--sim-s 3600`, Greasby `--sim-s 7200`. Runs are
single-threaded, so parallelise across cores (Arrowe Park about 3 minutes,
Greasby about 10).

## Route-wide tool

A separate chain pre-computes a full-bore rupture at 1 km intervals along the
whole corridor, so the map can snap a click anywhere on the pipeline to the
nearest footprint. It is a screening layer, not the site-specific numbers
above.

The corridor centreline is about 400 km once the feeder lines are included,
which gives 405 points. Each is an 8 km domain at 20 m, worst-case weather
(F2, calm night), full-bore, 7200 s, with the same 20 m crater as the
committed Arrowe Park scenarios. Three things are worth knowing:

- **Section length from the published AGI and BVS positions.** A rupture only
  drains the section between the two bracketing isolation facilities, so
  `generate_rupture_segments.py` snaps the eight AGIs and eleven BVSs to the
  centreline and gives each point the distance between the pair it sits
  between. Sections run from 4.6 km on the Coastal stub to 22.9 km, median
  11.8 km, against the old 16 km assumption. Sixteen points on short skeleton
  fragments fall back to the median.
- **20 m crater, one cell per grid.** At 20 m resolution the crater is a single
  cell, so on flat ground the gas can pile up and stall the solver. The runner
  has a wall-clock timeout and re-runs any stalled point at 10 m resolution,
  where the same crater covers 2x2 cells. Footprints run from about 0.4 km² in
  the Peak District valleys to 4 km² on the flat coastal plain; a smaller
  crater injects the same mass faster, so it does not simply shrink the result.
- **Wind from the west only.** The footprints are for one wind direction.
  They show where the cloud goes in calm stable conditions, not the envelope
  of every wind direction.

```bash
python3 scripts/generate_rupture_points.py     # data/processed/rupture_points.json
python3 scripts/generate_rupture_segments.py   # data/processed/rupture_segments.json
python3 scripts/download_missing_lidar.py      # corridor + 4 km buffer tiles
python3 scripts/rupture_route_batch.py --workers 8   # ~2-3 days, idempotent
python3 scripts/14_rupture_route_publish.py    # copies to app/public/data/rupture_route/
```

`rupture_route_batch.py` skips points whose contours already exist, so a
crashed run can be restarted. The frontend reads only
`app/public/data/rupture_route/summary.json` plus the per-point GeoJSON, and
loads the clicked point's footprint on demand.

## Key modules

- `scripts/rupture_lib/blowdown.py` — gas-phase source term
- `scripts/rupture_lib/twodee_io.py` — TWODEE input writers
- `scripts/rupture_lib/dem.py` — LIDAR to GRD
- `scripts/rupture_lib/scenarios.py` — Arrowe Park + Greasby domains
- `scripts/rupture_lib/postprocess.py` — NetCDF to GeoJSON
- `scripts/11_rupture_dispersion.py` — the run driver
