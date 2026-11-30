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
  // Long ArcGIS popups and identifiers; the card already has the short
  // description and the layer label.
  "popup", "global_id", "link", "estimated",
  // Already restated by the construction/heritage detail lines.
  "category_label", "grade", "area_ha",
  // Restated by the gas network detail lines, or constant in the source.
  "owner", "near_pipeline",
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
  ["gas-network-near-fill", "gas-network-fill"],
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
    label: "Project Boundary",
    color: "#FF4500",
    detail: () =>
      "The project boundary Peak Cluster is consulting on in November 2026. " +
      "It is the maximum area within which permanent pipeline infrastructure " +
      "and temporary construction, access and mitigation works may be located.",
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
  "gas-network-fill": {
    label: "Gas Network",
    color: "#38BDF8",
    hiddenKeys: ["pipe_name", "distance_m"],
    detail: (p) => {
      const name = String(p.pipe_name || "National Gas pipeline");
      const diameter = p.diameter_m ? `${p.diameter_m}mm` : "";
      const distance = p.distance_m;
      const parts = [name];
      if (diameter) parts.push(diameter);
      if (distance === 0) parts.push("crosses the project boundary");
      else if (distance !== undefined && distance !== null) {
        parts.push(`${distance}m from project boundary`);
      }
      return parts.join(" \u2014 ");
    },
  },
  "gas-network-near-fill": {
    label: "Gas Network Near Pipeline",
    color: "#F43F5E",
    hiddenKeys: ["pipe_name", "distance_m"],
    detail: (p) => {
      const name = String(p.pipe_name || "National Gas pipeline");
      return `${name} \u2014 within 1km of the project boundary`;
    },
  },
  "construction-fill": {
    label: "Construction Area",
    color: "#FB923C",
    hiddenKeys: ["name"],
    detail: (p) => {
      const label = String(p.category_label || p.name || "Construction area");
      const area = p.area_ha ? ` (${p.area_ha} ha)` : "";
      return `${label}${area}`;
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
    detail: () => "Area with line-of-sight to the Coastal AGI's 10m vent stack",
  },
  "heritage-fill": {
    label: "Cultural Heritage",
    color: "#C084FC",
    hiddenKeys: ["name"],
    detail: (p) => {
      const label = String(p.category_label || p.name || "Heritage designation");
      const area = p.area_ha ? ` (${p.area_ha} ha)` : "";
      return `${label}${area}`;
    },
  },
  "heritage-circles": {
    label: "Listed Building",
    color: "#FDE047",
    hiddenKeys: ["name", "distance_m"],
    detail: (p) => {
      const grade = p.grade ? `Grade ${p.grade} listed building` : "Listed building";
      const distance = p.distance_m;
      return distance !== undefined && distance !== null
        ? `${grade} \u2014 ${distance}m from project boundary`
        : grade;
    },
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
      return distance ? `${name} \u2014 ${distance}m from project boundary` : String(name);
    },
  },
  "property-clusters": {
    label: "Property Values",
    color: "#3B82F6",
    detail: (p) => {
      const count = p.point_count;
      return count ? `${count} postcodes` : "Property values";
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
    label: "AGI",
    color: "#FF4500",
    detail: (p: Record<string, unknown>) => {
      const parts: string[] = [];
      if (p.name) parts.push(String(p.name));
      if (p.height_m) parts.push(`${p.height_m}m vent stack`);
      else if (p.height_note) parts.push(String(p.height_note));
      if (p.footprint) parts.push(String(p.footprint));
      return parts.join(" \u2014 ");
    },
  },
  "bvs-circles": {
    label: "Block Valve Station",
    color: "#E5E7EB",
    detail: (p: Record<string, unknown>) => {
      const parts: string[] = [];
      if (p.name) parts.push(String(p.name));
      if (p.footprint) parts.push(String(p.footprint));
      return parts.length > 0
        ? `Block valve station (${parts.join(", ")})`
        : "Block valve station";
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
    ([key, value]) =>
      value !== null &&
      value !== undefined &&
      !HIDDEN_FEATURE_KEYS.has(key) &&
      !redundant.includes(key),
  );
}
