"""Download the LIDAR tiles the corridor crosses but data/Lidar lacks.

The corridor runs Leasowe to Cauldon. `01` analysis showed it crosses 46 5km
tiles, of which 28 are already in data/Lidar. This fetches the other 18 from
the Defra Data Services Platform using the direct tile URL.

    python3 scripts/download_missing_lidar.py

Idempotent: tiles already present are skipped. Tile name -> DSP name mapping
uses the 5km tile's south-west corner expressed in kilometres inside its
100km square, e.g. SJ28SW -> SJ2080.
"""

import os
import sys
import urllib.request

MISSING = (
    "SJ55NE SJ56SE SJ56SW SJ65NW SJ66SE SJ66SW SJ76NE SJ76SE SJ76SW "
    "SJ86NE SJ86NW SJ86SE SJ87NE SJ87SE SJ95NE SJ98SE SJ98SW SK04NE"
).split()

PREFIXES = {"SJ": (300000, 300000), "SK": (400000, 300000)}
QUADRANT = {"sw": (0, 0), "se": (5000, 0), "nw": (0, 5000), "ne": (5000, 5000)}


def dsp_name(tile: str) -> str:
    prefix = tile[:2]
    te, tn = int(tile[2]), int(tile[3])
    quadrant = tile[4:].lower()
    base_e, base_n = PREFIXES[prefix]
    de, dn = QUADRANT[quadrant]
    sw_e = base_e + te * 10000 + de
    sw_n = base_n + tn * 10000 + dn
    return f"{prefix}{(sw_e - base_e) // 1000:02d}{(sw_n - base_n) // 1000:02d}"


def main() -> int:
    out_dir = "data/Lidar"
    os.makedirs(out_dir, exist_ok=True)
    failed = []
    for tile in MISSING:
        out = f"{out_dir}/lidar_composite_dtm-2022-1-{tile.lower()}.zip"
        if os.path.exists(out) and os.path.getsize(out) > 0:
            print(f"skip   {tile}", flush=True)
            continue
        d = dsp_name(tile)
        url = (
            "https://environment.data.gov.uk/tiles/collections/survey/"
            f"lidar_composite_dtm/2022/1/{d}?subscription-key=dspui"
        )
        print(f"fetch  {tile} ({d}) ...", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=600) as resp, open(out, "wb") as fh:
                fh.write(resp.read())
            print(f"ok     {tile} {os.path.getsize(out) // (1 << 20)} MB", flush=True)
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"FAIL   {tile}: {exc}", flush=True)
            if os.path.exists(out):
                os.remove(out)
            failed.append(tile)
    print("done. failed:", failed or "none", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
