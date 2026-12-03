"""Generate rupture points along the corridor centreline, ~1 km apart.

Rasterises the current project boundary, skeletonises it to a centreline, and samples a
point every SPACING_M metres along every branch (trunk and feeders). Output is
data/processed/rupture_points.json, a list of {id, e, n} in BNG.
"""

import json
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import mapping
from skimage import morphology

ROOT = Path(__file__).resolve().parent.parent
RES = 20.0
SPACING_M = 1000.0


def to_bng(px: int, py: int, minx: float, maxy: float) -> tuple[float, float]:
    # raster row 0 is the northern edge (from_origin places origin top-left)
    return (minx + (px + 0.5) * RES, maxy - (py + 0.5) * RES)


def main() -> None:
    cor = gpd.read_file(ROOT / "data" / "manual" / "corridor_aligned.geojson").to_crs("EPSG:27700")
    geom = cor.geometry.union_all()
    minx, miny, maxx, maxy = geom.bounds
    nx_ = int((maxx - minx) / RES) + 2
    ny_ = int((maxy - miny) / RES) + 2

    mask = rasterize(
        [(mapping(geom), 1)],
        out_shape=(ny_, nx_),
        transform=from_origin(minx, maxy, RES, RES),
        fill=0,
        dtype="uint8",
    )
    skel = morphology.skeletonize(mask > 0)
    rows, cols = np.nonzero(skel)
    pts = set(zip(cols.tolist(), rows.tolist()))

    # adjacency graph over skeleton pixels
    graph = nx.Graph()
    for (px, py) in pts:
        for dpx in (-1, 0, 1):
            for dpy in (-1, 0, 1):
                if dpx == 0 and dpy == 0:
                    continue
                nb = (px + dpx, py + dpy)
                if nb in pts:
                    graph.add_edge((px, py), nb)

    # Decompose into straight runs between branch nodes (degree != 2), so
    # branches are each walked once without backtracking.
    branch_nodes = [n for n in graph.nodes if graph.degree(n) != 2]
    edges: list[list[tuple[int, int]]] = []
    seen = set()
    for start in branch_nodes:
        for nbr in graph.neighbors(start):
            if (start, nbr) in seen:
                continue
            path = [start, nbr]
            prev, cur = start, nbr
            while graph.degree(cur) == 2:
                nxt = [n for n in graph.neighbors(cur) if n != prev][0]
                path.append(nxt)
                prev, cur = cur, nxt
            for a, b in zip(path, path[1:]):
                seen.add((a, b))
                seen.add((b, a))
            edges.append(path)

    # Sample each edge every SPACING_M.
    points = []
    for path in edges:
        coords = [to_bng(px, py, minx, maxy) for px, py in path]
        cum = [0.0]
        for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
            cum.append(cum[-1] + ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5)
        total = cum[-1]
        step = 0.0
        while step <= total:
            # walk to the sample distance
            i = np.searchsorted(cum, step, side="right") - 1
            i = max(0, min(i, len(cum) - 2))
            frac = (step - cum[i]) / (cum[i + 1] - cum[i]) if cum[i + 1] > cum[i] else 0.0
            x = coords[i][0] + frac * (coords[i + 1][0] - coords[i][0])
            y = coords[i][1] + frac * (coords[i + 1][1] - coords[i][1])
            points.append((round(x, 1), round(y, 1)))
            step += SPACING_M

    # De-duplicate (junction points appear once per adjacent edge) and order
    # west-to-east along the corridor.
    unique = sorted(set(points))
    out = [{"id": f"rp{i:04d}", "e": e, "n": n} for i, (e, n) in enumerate(unique)]
    (ROOT / "data" / "processed" / "rupture_points.json").write_text(
        json.dumps(out, indent=1)
    )
    print(f"wrote {len(out)} rupture points to data/processed/rupture_points.json")


if __name__ == "__main__":
    main()
