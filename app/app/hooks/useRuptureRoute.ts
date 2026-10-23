"use client";

import { useCallback, useEffect, useState } from "react";

/** One pre-computed rupture point along the corridor. */
export interface RoutePoint {
  id: string;
  e: number;
  n: number;
  lng: number;
  lat: number;
  area_4pct_km2: number | null;
  max_extent_m: number | null;
}

/** Distance between two lon/lat points in metres (equirectangular). */
function distanceM(a: [number, number], b: [number, number]): number {
  const rad = Math.PI / 180;
  const latMid = (a[1] + b[1]) / 2;
  const dx = (a[0] - b[0]) * rad * Math.cos(latMid * rad) * 6371000;
  const dy = (a[1] - b[1]) * rad * 6371000;
  return Math.sqrt(dx * dx + dy * dy);
}

/**
 * Loads the route-wide rupture point index and finds the nearest point to a
 * clicked location. Points are pre-computed once by rupture_route_batch.py and
 * committed to /data/rupture_route/summary.json, so the browser only fetches
 * the footprint of the point that was actually clicked.
 */
export function useRuptureRoute() {
  const [points, setPoints] = useState<RoutePoint[]>([]);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/rupture_route/summary.json`,
        );
        if (!response.ok) throw new Error(String(response.status));
        const json = (await response.json()) as RoutePoint[];
        if (!cancelled) {
          setPoints(json);
          setReady(true);
        }
      } catch {
        if (!cancelled) setPoints([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const findNearest = useCallback(
    (lng: number, lat: number): RoutePoint | null => {
      let best: RoutePoint | null = null;
      let bestD = Infinity;
      for (const p of points) {
        const d = distanceM([p.lng, p.lat], [lng, lat]);
        if (d < bestD) {
          bestD = d;
          best = p;
        }
      }
      return best;
    },
    [points],
  );

  return { points, ready, findNearest };
}
