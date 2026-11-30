export const ACCENT = "#FDC700";

/** Geometry, provenance and internal keys, all covered by the layer label or
 *  its description, so showing them raw only adds noise. */
export const HIDDEN_FEATURE_KEYS = new Set([
  "lat", "lon", "easting", "northing", "geometry", "area_km2",
  "target", "observer_height_m", "analysis_radius_km",
  "constraint_type", "visible_cells", "section",
  "kind", "threshold_pct",
  // Already spelled out by the layer's detail text, so listing them again in
  // the property table just repeats the same paragraph.
  "narrative", "summary", "note", "category",
]);

export type ClickedFeature = {
  layerId: string;
  layerLabel: string;
  color: string;
  detail?: string;
  properties: Record<string, unknown>;
  longitude: number;
  latitude: number;
};

export type LayerInfo = {
  label: string;
  color: string;
  detail?: (props: Record<string, unknown>) => string;
  /** Properties this layer already states in its detail text, so the feature
   *  card would only repeat them. */
  hiddenKeys?: string[];
};

/** Layers that are nested by construction, so a point inside the innermost one
 *  also falls inside every outer one. Listing them worst-first lets a hit on
 *  several collapse to the single most severe, which is the only one a reader
 *  needs. */
const EXCLUSIVE_GROUPS: string[][] = [
  ["rupture-10pct-fill", "rupture-7pct-fill", "rupture-4pct-fill"],
];

/**
 * Drops layers that are superseded by a more severe one at the same point.
 * Preserves the incoming order of everything else.
 */
export function collapseNestedLayers(layerIds: string[]): string[] {
  const present = new Set(layerIds);
  const suppressed = new Set<string>();
  for (const group of EXCLUSIVE_GROUPS) {
    const winner = group.find((id) => present.has(id));
    if (!winner) continue;
    for (const id of group) {
      if (id !== winner) suppressed.add(id);
    }
  }
  return layerIds.filter((id) => !suppressed.has(id));
}

export const LAYER_INFO: Record<string, LayerInfo> = {  "corridor-fill": {
    label: "New pipeline path",
    color: "#FF4500",
    detail: () =>
      "The pipeline route as currently proposed, published in September 2026.",
  },
  "buffer-500m": {
    label: "500m Buffer Zone",
    color: "#FFA500",
  },
  "buffer-1km": {
    label: "1km Buffer Zone",
    color: "#FDC700",
  },
  "buffer-2km": {
    label: "2km Buffer Zone",
    color: "#FDC700",
  },
  "scoping-def1-fill": {
    label: "Old pipeline path",
    color: "#94A3B8",
    detail: () =>
      "The area consulted on in phase 1. This was much wider than a pipeline " +
      "route: it also covered land for construction, access roads and " +
      "compounds, and the search areas for the proposed AGIs. It has been " +
      "replaced by the new route.",
  },
  "changes-fill": {
    label: "Route Changes",
    color: "#38BDF8",
    // The detail already opens with the change's name.
    hiddenKeys: ["name"],
    detail: (p) => {
      const name = String(p.name || "Change");
      // `summary` restates the change in the third person, attributed to Peak
      // Cluster. `narrative` is the developer's verbatim first-person wording
      // and is only a fallback, so a newly published change still reads right.
      const summary = String(p.summary || p.narrative || "");
      return summary ? `${name}. ${summary}` : name;
    },
  },
  "env-fill": {
    label: "Protected Site",
    color: "#22C55E",
    detail: (p) => {
      const name = p.name || p.SSSI_NAME || "";
      const codes = String(p.constraint_type || p.designation || "")
        .split(",")
        .map((code) => code.trim())
        .filter(Boolean);
      const labels: Record<string, string> = {
        sac: "Special Area of Conservation",
        spa: "Special Protection Area",
        ramsar: "Ramsar site",
        sssi: "SSSI",
        nnr: "National Nature Reserve",
        lnr: "Local Nature Reserve",
        ancient_woodland: "Ancient woodland",
        national_park: "National Park",
      };
      const type = codes
        .map((code) => labels[code] ?? code.toUpperCase())
        .join(", ");
      return name ? `${type}: ${name}` : type || "Environmental designation";
    },
  },
  "viewshed-fill": {
    label: "Visual Impact Zone",
    color: "#A855F7",
    detail: () => "Area with line-of-sight to the 50m Potential Coastal AGI Location vent stack",
  },
  "sinks-fill": {
    label: "CO\u2082 Pooling Risk",
    color: "#DC2626",
    detail: (p) => {
      const depth = p.max_depth_m;
      const area = p.area_ha;
      const parts: string[] = [];
      if (depth) parts.push(`depth: ${depth}m`);
      if (area) parts.push(`area: ${area} ha`);
      return parts.length > 0
        ? `Topographic sink where leaked CO\u2082 would accumulate (${parts.join(", ")})`
        : "Topographic depression where leaked CO\u2082 would accumulate";
    },
  },
  "schools-circles": {
    label: "School",
    color: "#FBBF24",
    detail: (p) => {
      const name = p.name || "";
      const distance = p.distance_m;
      return distance ? `${name} \u2014 ${distance}m from pipeline` : String(name);
    },
  },
  "property-circles": {
    label: "Property Impact",
    color: "#3B82F6",
    detail: (p) => {
      const pc = p.postcode || "";
      const dep = p.depreciation_pct;
      return dep ? `${pc}: estimated ${dep}% depreciation` : String(pc);
    },
  },
  "rupture-4pct-fill": {
    label: "CO₂ Cloud, 4% (dangerous)",
    color: "#F97316",
    detail: () =>
      "Peak CO₂ reached 4% by volume at head height. This is the NIOSH threshold " +
      "for immediate danger to life and health: laboured breathing, headache, " +
      "confusion and impaired judgement within minutes. People here would " +
      "struggle to understand what is happening or to decide where to go.",
  },
  "rupture-7pct-fill": {
    label: "CO₂ Cloud, 7% (life-threatening)",
    color: "#EF4444",
    detail: () =>
      "Peak CO₂ reached 7% by volume. Dizziness, visual disturbance and loss of " +
      "consciousness within a few minutes. Anyone who collapses here cannot " +
      "escape, and because CO₂ is denser than air it is thickest at ground level.",
  },
  "rupture-10pct-fill": {
    label: "CO₂ Cloud, 10% (potentially fatal)",
    color: "#B91C1C",
    detail: () =>
      "Peak CO₂ reached 10% by volume. Convulsions and rapid unconsciousness, " +
      "fatal without immediate rescue. Petrol and diesel engines also stall in " +
      "air this deprived of oxygen, which at Satartia in 2020 left residents " +
      "unable to drive out and delayed emergency vehicles reaching them.",
  },
  "agi-circles": {
    label: "Potential AGI Location",
    color: "#FF4500",
    detail: (p: Record<string, unknown>) => {
      const parts: string[] = [];
      if (p.name) parts.push(String(p.name));
      if (p.height_m) parts.push(`${p.height_m}m tower`);
      if (p.footprint) parts.push(String(p.footprint));
      return parts.join(" \u2014 ");
    },
  },
};

/**
 * Properties worth listing on a clicked feature's card: the global noise
 * filter, plus whatever the layer already states in its detail text.
 */
export function visibleProperties(
  feature: ClickedFeature,
): [string, unknown][] {
  const redundant = LAYER_INFO[feature.layerId]?.hiddenKeys ?? [];
  return Object.entries(feature.properties).filter(
    ([key]) => !HIDDEN_FEATURE_KEYS.has(key) && !redundant.includes(key),
  );
}
