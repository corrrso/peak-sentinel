# Wirral wind climatology (ERA5, 2016-2025)

Source: ERA5 single-level hourly reanalysis at 53.5 N, 3.0 W, the nearest
grid point to the Wirral scenarios. 87,672 hourly records cover 2016-01-01 to
2025-12-31 with no gaps. File:
`data/winds/reanalysis-era5-single-levels-timeseries-sfcyo22bf8f.csv`, columns
`valid_time, u10, v10, latitude, longitude` with `u10`/`v10` the 10 m
eastward/northward components in m/s.

## Wind speed

Mean 5.30 m/s, median 5.02 m/s, 90th percentile 8.79 m/s.

| Threshold | Share of hours below |
|---|---|
| 2 m/s | 8.4% |
| 3 m/s | 19.7% |
| 5 m/s | 49.7% |
| 8 m/s | 85.1% |

## Direction (from)

| Sector | Frequency |
|---|---|
| W | 18.3% |
| NW | 16.5% |
| SW | 16.0% |
| SE | 14.5% |
| S | 12.7% |
| E | 9.9% |
| N | 6.7% |
| NE | 5.5% |

Prevailing winds are broadly westerly to southerly: W, NW and SW together
account for half the year.

## What this says about the design cases

The three committed weather cases stand up against the climatology.

- `d5` (neutral, 5 m/s westerly) is literally the median wind speed, and W is
  the most common direction (18.3%).
- `sw4` (south-westerly, 4 m/s) matches the SW sector (16.0%), though at 4 m/s
  it is calmer than the SW-sector median of 5.6 m/s.
- `f2` (stable, 2 m/s westerly) represents the 8.4% of hours below 2 m/s. It
  is the dense-gas worst case and not a rare edge: it happens about one hour in
  twelve.

Low-wind hours are not confined to any one direction. The sectors with the
highest share of sub-2 m/s hours are N and NE (about 17% each), but those are
the least common directions overall, so the absolute number of low-wind hours
is spread across the compass.

## Stability (Pasquill classes)

The ERA5 file carries wind only, so stability comes from a separate source:
hourly surface observations for Liverpool (033180) and Hawarden (033210), the
two Metar stations nearest the Wirral, downloaded from the NOAA global hourly
archive and classified with the Turner (1964) Pasquill method. 96,824 hours
across 2023-2025, processed by `scripts/wind_stability.py`.

| Class | Meaning | Frequency |
|---|---|---|
| D | Neutral | 41.8% |
| C | Slightly unstable | 22.9% |
| E | Stable | 11.0% |
| F | Very stable | 7.9% |
| B | Unstable | 6.5% |
| B-C | | 5.9% |
| C-D | | 3.4% |
| A-B | | 0.8% |
| A | Very unstable | 0.0% |

Neutral (D) is the single most common class at 42% of hours, and stable
conditions (E plus F) occur 18.8% of the time. Low-wind stable, the dense-gas
worst case, is 11.8% of hours. This validates the two design cases: `d5`
represents the most common class at the median wind speed, and `f2` represents
a stable regime that happens about one hour in five, not a rare edge.

Caveat: the stations sit about 15 km east and south of the Wirral, and the
classification ignores cloud base height, so these are screening frequencies,
not a site-specific stability study.
