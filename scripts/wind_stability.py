"""Pasquill-Gifford-Turner stability classification from NOAA ISD.

Reads hourly surface observations for Liverpool (033180) and Hawarden
(033210), the two Metar stations nearest the Wirral, and classifies each hour
into a Pasquill stability class using the Turner (1964) method: solar
elevation sets daytime insolation, cloud cover sets the night-time class, and
surface wind speed sets the final letter.

This fills the gap left by the ERA5 wind file, which carries speed and
direction but no temperature or cloud, and so cannot say how often the stable
(F2) and neutral (D5) design conditions actually occur.

Usage: python scripts/wind_stability.py
"""
import csv
import math
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

METEODIR = Path("data/raw/meteo")


def solar_elevation_deg(lat_deg, lon_deg, dt_utc):
    """Solar elevation in degrees (positive above horizon)."""
    lat = math.radians(lat_deg)
    # day of year
    doy = dt_utc.timetuple().tm_yday
    # solar declination (Cooper)
    dec = math.radians(23.44) * math.sin(2 * math.pi * (284 + doy) / 365.0)
    # fractional hour in UTC
    hour = dt_utc.hour + dt_utc.minute / 60.0
    # hour angle (solar noon ~12 UTC at longitude 0, adjust for longitude)
    ha = math.radians(15.0 * (hour - 12.0) + lon_deg)
    sin_alt = (math.sin(lat) * math.sin(dec)
               + math.cos(lat) * math.cos(dec) * math.cos(ha))
    return math.degrees(math.asin(max(-1.0, min(1.0, sin_alt))))


def pasquill_class(speed_ms, elevation_deg, coverage_okta):
    """Turner (1964) Pasquill class A-F for one hour.

    Wind-speed rows follow the standard bins (<2, 2-3, 3-5, 5-6, >6 m/s).
    """
    row = 0
    if speed_ms >= 2.0:
        row = 1
    if speed_ms >= 3.0:
        row = 2
    if speed_ms >= 5.0:
        row = 3
    if speed_ms >= 6.0:
        row = 4
    if elevation_deg > 0.0:
        if elevation_deg > 60.0:
            insol = "strong"
        elif elevation_deg > 35.0:
            insol = "moderate"
        else:
            insol = "slight"
        # reduce insolation for cloud: one step for 5-6 oktas, two for 7-8
        order = ["strong", "moderate", "slight"]
        if coverage_okta is not None:
            idx = order.index(insol)
            if coverage_okta >= 7:
                idx = min(idx + 2, 2)
            elif coverage_okta >= 5:
                idx = min(idx + 1, 2)
            insol = order[idx]
        day = {
            "strong":   ["A", "A-B", "B", "C", "C"],
            "moderate": ["A-B", "B", "B-C", "C-D", "D"],
            "slight":   ["B", "C", "C", "D", "D"],
        }
        return day[insol][row]
    clear = (coverage_okta is None) or (coverage_okta <= 3)
    night = {
        True:  ["F", "F", "E", "D", "D"],
        False: ["E", "E", "D", "D", "D"],
    }
    return night[clear][row]


def parse_isd_files():
    """Yield (speed_ms, elevation_deg, coverage_okta) for valid hours."""
    # station metadata: lat/lon are read from the file itself
    for path in sorted(METEODIR.glob("*.csv")):
        with open(path) as f:
            reader = csv.DictReader(f)
            for row in reader:
                lat = float(row["LATITUDE"])
                lon = float(row["LONGITUDE"])
                dt = datetime.strptime(row["DATE"], "%Y-%m-%dT%H:%M:%S")
                # wind speed (tenths of m/s) from WND
                wnd = row.get("WND", "").split(",")
                if len(wnd) < 5 or wnd[3] in ("", "9999"):
                    continue
                try:
                    speed = float(wnd[3]) / 10.0
                except ValueError:
                    continue
                if speed > 99:
                    continue
                # total cloud coverage (oktas) from GF1
                coverage = None
                gf1 = row.get("GF1", "").split(",")
                if len(gf1) >= 1 and gf1[0] not in ("", "99"):
                    try:
                        coverage = int(gf1[0])
                        if coverage == 9:  # obscured
                            coverage = 8
                    except ValueError:
                        coverage = None
                elev = solar_elevation_deg(lat, lon, dt)
                yield speed, elev, coverage


def main():
    classes = {"A": 0, "A-B": 0, "B": 0, "B-C": 0, "C": 0, "C-D": 0, "D": 0, "E": 0, "F": 0}
    n = 0
    for speed, elev, coverage in parse_isd_files():
        cls = pasquill_class(speed, elev, coverage)
        classes[cls] += 1
        n += 1
    print(f"Classified {n} hours")
    print("Pasquill class frequency:")
    for cls in ["A", "A-B", "B", "B-C", "C", "C-D", "D", "E", "F"]:
        if classes[cls]:
            print(f"  {cls:4s} {classes[cls]/n*100:5.1f}%  {'#'*int(classes[cls]/n*100)}")
    # the two design classes of interest
    print()
    print(f"Stable (E+F): {(classes['E']+classes['F'])/n*100:.1f}%")
    print(f"Neutral (D): {classes['D']/n*100:.1f}%")
    # low-wind stable (the f2 worst case): wind < 3 and class E/F
    low_stable = 0
    for speed, elev, coverage in parse_isd_files():
        cls = pasquill_class(speed, elev, coverage)
        if speed < 3.0 and cls in ("E", "F"):
            low_stable += 1
    print(f"Low-wind (<3 m/s) stable: {low_stable/n*100:.1f}%")


if __name__ == "__main__":
    main()
