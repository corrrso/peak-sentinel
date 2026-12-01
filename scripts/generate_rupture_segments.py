"""Work out the isolated section length at each rupture point.

Peak Cluster's November 2026 map gives the real AGI and BVS positions. A rupture
drains only the section between the two bracketing isolation facilities (AGIs
and BVSs both carry valves), so the inventory is set by the distance between
them along the corridor, not by a blanket 16 km spacing.

The corridor is rasterised and skeletonised the same way as
generate_rupture_points.py, so the facilities and the rupture points share one
linear reference. A Dijkstra pass from every facility gives each rupture point
its distance to the nearest facilities; the two smallest are the bracketing
pair and their sum is the section length.

Output: data/processed/rupture_segments.json, one entry per rupture point with
the section length in metres and the two facilities that bound it.
"""

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import mapping
from skimage import morphology

ROOT = Path(__file__).resolve().parent.parent
RES = 50.0  # coarser than the 20 m point grid: section lengths are km-scale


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
    index = {(int(c), int(r)): i for i, (r, c) in enumerate(zip(rows, cols))}

    # sparse 8-connected graph over skeleton pixels, edge weight in metres
    offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    src, dst, wgt = [], [], []
    for (c, r), i in index.items():
        for dc, dr in offsets:
            j = index.get((c + dc, r + dr))
            if j is not None:
                src.append(i)
                dst.append(j)
                wgt.append(RES * (2 ** 0.5 if dc and dr else 1.0))
    n = len(index)
    graph = coo_matrix((wgt, (src, dst)), shape=(n, n)).tocsr()

    def to_px(e: float, n_: float) -> tuple[int, int]:
        return (int((e - minx) / RES), int((maxy - n_) / RES))

    # facilities: AGIs and BVSs, both carry isolation valves
    facs = []
    for path, prefix in [
        (ROOT / "data" / "manual" / "agi_sites_official.geojson", "AGI"),
        (ROOT / "data" / "manual" / "bvs_sites_official.geojson", "BVS"),
    ]:
        g = gpd.read_file(path).to_crs("EPSG:27700")
        for i, row in g.iterrows():
            c = row.geometry.centroid
            name = row.get("name") if prefix == "AGI" else f"BVS {i + 1}"
            px, py = to_px(c.x, c.y)
            # snap to the nearest skeleton pixel (search a small window first)
            best, bestd = None, 1e18
            for rad in (2, 5, 10, 20, 40):
                for dc in range(-rad, rad + 1):
                    for dr in range(-rad, rad + 1):
                        j = index.get((px + dc, py + dr))
                        if j is None:
                            continue
                        d = dc * dc + dr * dr
                        if d < bestd:
                            best, bestd = j, d
                if best is not None:
                    break
            if best is not None:
                facs.append({"name": name, "node": best, "e": round(c.x), "n": round(c.y)})

    if not facs:
        raise SystemExit("no facilities could be snapped to the corridor skeleton")

    # distances from each facility to every skeleton pixel
    dist = dijkstra(graph, directed=False, indices=[f["node"] for f in facs])

    # Facility-to-facility distances, so a point can be tested for lying on the
    # path between two of them (the real definition of the isolated section).
    nf = len(facs)
    fdist = np.zeros((nf, nf))
    for i, f in enumerate(facs):
        for j, g in enumerate(facs):
            fdist[i, j] = dist[i, g["node"]]

    points = json.loads((ROOT / "data" / "processed" / "rupture_points.json").read_text())
    out = []
    for p in points:
        px, py = to_px(p["e"], p["n"])
        node = index.get((px, py))
        if node is None:
            # snap to nearest skeleton pixel within a small window
            best, bestd = None, 1e18
            for dc in range(-3, 4):
                for dr in range(-3, 4):
                    j = index.get((px + dc, py + dr))
                    if j is None:
                        continue
                    if dc * dc + dr * dr < bestd:
                        best, bestd = j, dc * dc + dr * dr
            node = best
        if node is None:
            out.append({"id": p["id"], "section_m": None, "facilities": []})
            continue
        dpoint = np.array([dist[k, node] for k in range(nf)])
        best = None
        for i in range(nf):
            for j in range(i + 1, nf):
                dij = fdist[i, j]
                if not np.isfinite(dij) or dij <= 0:
                    continue
                # the point lies on the path between i and j when the two legs
                # add up to the direct distance between them
                if abs(dij - (dpoint[i] + dpoint[j])) <= 1.5 * RES:
                    if best is None or dij < best[0]:
                        best = (float(dij), i, j)
        if best:
            out.append({
                "id": p["id"],
                "section_m": round(best[0]),
                "facilities": [facs[best[1]]["name"], facs[best[2]]["name"]],
            })
        else:
            # fall back to the two nearest facilities
            ds = sorted((float(dpoint[k]), facs[k]["name"]) for k in range(nf) if np.isfinite(dpoint[k]))
            out.append({
                "id": p["id"],
                "section_m": round(sum(d for d, _ in ds[:2])) if len(ds) >= 2 else None,
                "facilities": [name for _, name in ds[:2]],
            })

    # A handful of points sit on a skeleton fragment with fewer than two
    # facilities reachable. Give them the median so the batch has a length for
    # every point, and mark it so the report can say it was a fallback.
    known = sorted(o["section_m"] for o in out if o["section_m"])
    median = known[len(known) // 2] if known else 16000
    for o in out:
        if not o["section_m"]:
            o["section_m"] = median
            o["fallback"] = True

    (ROOT / "data" / "processed" / "rupture_segments.json").write_text(json.dumps(out, indent=1))
    lengths = sorted(o["section_m"] for o in out)
    fallbacks = sum(1 for o in out if o.get("fallback"))
    print(f"wrote {len(out)} points, {fallbacks} using the median fallback")
    print(f"section length m: min {lengths[0]} | median {median} | max {lengths[-1]}")
    print("facilities:", len(facs))


if __name__ == "__main__":
    main()
