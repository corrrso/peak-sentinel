"""
04_gas_network.py — National Gas transmission network near the project boundary.

Downloads National Gas's national pipeline shapefile and clips it to the area
around Peak Cluster's November 2026 project boundary. Pipes within 1 km of the
boundary are also written as a separate layer so the map can highlight them.

The gas network is the National Transmission System, not the local distribution
network. The source is the public National Gas network route map download
("Gas_Pipe" shapefile), last published 3 June 2026.

Input:  data/processed/corridor.geojson
Output: data/processed/gas_network.geojson       (within 15 km)
        data/processed/gas_network_near.geojson  (within 1 km)
        data/raw/national_gas/                   (cached download)
"""

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import geopandas as gpd
import requests

from scripts.utils import (
    PROCESSED_DIR, RAW_DIR, load_geojson, save_geojson, to_bng, CRS_BNG,
)

GAS_PIPE_URL = (
    "https://www.nationalgas.com/sites/default/files/documents/"
    "Gas_Pipe_03062026_0.zip"
)

CACHE_DIR = RAW_DIR / "national_gas"
NEAR_BUFFER_M = 1000
CONTEXT_BUFFER_M = 15000


def download_gas_pipe():
    """Download and extract the National Gas pipeline shapefile."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = CACHE_DIR / "Gas_Pipe.zip"

    if not zip_path.exists():
        print(f"  Downloading {GAS_PIPE_URL}")
        resp = requests.get(
            GAS_PIPE_URL,
            headers={"User-Agent": "peak-sentinel/1.0"},
            timeout=180,
        )
        resp.raise_for_status()
        zip_path.write_bytes(resp.content)
        print(f"  Saved {zip_path} ({len(resp.content) / 1024 / 1024:.1f} MB)")

    shp_files = list(CACHE_DIR.glob("Gas_Pipe_*/*.shp"))
    if not shp_files:
        with zipfile.ZipFile(zip_path) as archive:
            archive.extractall(CACHE_DIR)
        shp_files = list(CACHE_DIR.glob("Gas_Pipe_*/*.shp"))

    if not shp_files:
        raise SystemExit(f"No Gas_Pipe shapefile found under {CACHE_DIR}")
    return shp_files[0]


def main():
    print("=== 04_gas_network.py ===\n")

    corridor = load_geojson(PROCESSED_DIR / "corridor.geojson")
    corridor_union = to_bng(corridor).union_all()

    shp_path = download_gas_pipe()
    pipes = gpd.read_file(shp_path)
    if pipes.crs is None:
        pipes = pipes.set_crs(CRS_BNG)
    pipes = pipes.to_crs(CRS_BNG)
    pipes["geometry"] = pipes.geometry.buffer(0)

    pipes["distance_m"] = pipes.geometry.distance(corridor_union).round(0)
    pipes["near_pipeline"] = pipes["distance_m"] <= NEAR_BUFFER_M

    pipes = pipes.rename(columns={
        "PIPE_NAME": "pipe_name",
        "DIAMETER_M": "diameter_m",
        "PIPEGRADE": "pipe_grade",
        "Owner": "owner",
    })

    keep = [
        "pipe_name", "diameter_m", "pipe_grade", "owner",
        "distance_m", "near_pipeline", "geometry",
    ]

    context = gpd.clip(pipes, corridor_union.buffer(CONTEXT_BUFFER_M))
    context = context[keep]
    save_geojson(context, PROCESSED_DIR / "gas_network.geojson")

    near = gpd.clip(pipes, corridor_union.buffer(NEAR_BUFFER_M))
    near = near[keep]
    near["near_pipeline"] = True
    save_geojson(near, PROCESSED_DIR / "gas_network_near.geojson")

    print(f"\n  Gas pipes within {CONTEXT_BUFFER_M / 1000:.0f} km: {len(context)}")
    print(f"  Gas pipes within {NEAR_BUFFER_M / 1000:.0f} km: {len(near)}")
    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
