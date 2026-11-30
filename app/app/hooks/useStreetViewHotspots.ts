import { useMemo } from "react";
import type { StreetViewHotspot } from "../types";

const HOTSPOTS: StreetViewHotspot[] = [
  {
    agiName: "Coastal AGI",
    towerHeight: 10,
    towerLabel: "Coastal AGI Vent Stack",
    facility: { width: 80, depth: 80 },
    landmark: {
      name: "Leasowe Lighthouse",
      height: 30,
      silhouette: "lighthouse",
    },
    humanScale: true,
    showTerracedHouses: true,
    description:
      "Peak Cluster's November 2026 proposal is an AGI of about 80m × 80m " +
      "with a vent stack of up to 10m, next to the 30m Leasowe Lighthouse and " +
      "surrounding homes. The stack is much lower than the 50m proposed in " +
      "phase 1, but the site is still an industrial installation in a " +
      "residential and recreational area.",
  },
  {
    agiName: "Hope AGI",
    towerHeight: 10,
    towerLabel: "Hope AGI Vent Stack",
    facility: { width: 100, depth: 100 },
    landmark: {
      name: "St Peter's Church, Hope",
      height: 12,
      silhouette: "church",
    },
    humanScale: true,
    showTerracedHouses: true,
    description:
      "Hope AGI would sit next to Breedon Hope cement works, adding a " +
      "facility of about 100m × 100m with a vent stack of 5-10m to the " +
      "village skyline.",
  },
  {
    agiName: "Tunstead AGI",
    towerHeight: 10,
    towerLabel: "Tunstead AGI Vent Stack",
    facility: { width: 100, depth: 100 },
    landmark: {
      name: "Devonshire Dome, Buxton",
      height: 20,
      silhouette: "dome",
    },
    humanScale: true,
    showTerracedHouses: true,
    description:
      "Tunstead AGI would add a facility of about 100m × 100m with a vent " +
      "stack of 5-10m near Buxton, still below the height of the 20m " +
      "Devonshire Dome.",
  },
];

export function useStreetViewHotspots() {
  const hotspotMap = useMemo(() => {
    const map = new Map<string, StreetViewHotspot>();
    for (const h of HOTSPOTS) {
      map.set(h.agiName, h);
    }
    return map;
  }, []);

  return {
    getHotspot: (name: string) => hotspotMap.get(name) ?? null,
    hotspots: HOTSPOTS,
  };
}
