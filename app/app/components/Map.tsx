"use client";

import { useRef, useCallback, useMemo, useState, useEffect } from "react";
import MapGL, {
  Source,
  Layer,
  Marker,
  NavigationControl,
  MapRef,
} from "react-map-gl/maplibre";
import type { GeoJSON } from "geojson";
import type { LayerVisibility } from "../types";
import MapTooltip from "./MapTooltip";
import HighlightMarker from "./HighlightMarker";
import { type ClickedFeature } from "./map-layers";
import useMapInteractions from "../hooks/useMapInteractions";

const BASEMAP =
  "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";

const INITIAL_VIEW = {
  longitude: -2.45,
  latitude: 53.22,
  zoom: typeof window !== "undefined" && window.innerWidth < 768 ? 7.5 : 9,
};

/** Bounding box of every coordinate in a GeoJSON feature collection. */
function boundsOfGeojson(gj: GeoJSON): [[number, number], [number, number]] | null {
  let minLng = Infinity;
  let minLat = Infinity;
  let maxLng = -Infinity;
  let maxLat = -Infinity;
  const visit = (node: unknown): void => {
    if (!Array.isArray(node)) return;
    if (typeof node[0] === "number" && typeof node[1] === "number") {
      minLng = Math.min(minLng, node[0]);
      maxLng = Math.max(maxLng, node[0]);
      minLat = Math.min(minLat, node[1]);
      maxLat = Math.max(maxLat, node[1]);
      return;
    }
    for (const child of node) visit(child);
  };
  const fc = gj as { features?: { geometry?: { coordinates?: unknown } }[] };
  for (const feature of fc.features ?? []) {
    visit(feature.geometry?.coordinates);
  }
  if (!Number.isFinite(minLng)) return null;
  return [
    [minLng, minLat],
    [maxLng, maxLat],
  ];
}

interface MapProps {
  layers: LayerVisibility;
  ruptureScenarioId?: string | null;
  routeRuptureId?: string | null;
  onFlyTo?: (coords: { longitude: number; latitude: number }) => void;
  flyToTarget?: { longitude: number; latitude: number } | null;
  highlightLocation?: {
    longitude: number;
    latitude: number;
    label: string;
  } | null;
  onFeatureClick?: (feature: ClickedFeature | null) => void;
  onPostcodeClick?: (
    postcode: string,
    coords: { longitude: number; latitude: number },
  ) => void;
  onAgiClick?: (agiName: string) => boolean;
  onCorridorClick?: (lng: number, lat: number) => void;
  /** Frame the selected footprint. False on mode entry, so the map does not
   *  jump before the user has picked anything. */
  frameRupture?: boolean;
}

export default function Map({
  layers,
  ruptureScenarioId,
  routeRuptureId,
  flyToTarget,
  highlightLocation,
  onFeatureClick,
  onPostcodeClick,
  onAgiClick,
  onCorridorClick,
  frameRupture = true,
}: MapProps) {
  const mapRef = useRef<MapRef>(null);
  const [data, setData] = useState<Record<string, GeoJSON>>({});
  // Rupture contours load per scenario rather than up front: there are ten
  // of them and only one is shown at a time.
  const [ruptureData, setRuptureData] = useState<GeoJSON | null>(null);
  // A route-wide rupture point selected by clicking the corridor.
  const [routeRuptureData, setRouteRuptureData] = useState<GeoJSON | null>(null);
  // Which point the loaded contours belong to, so a new click does not frame
  // the previous point's footprint while the new one is still downloading.
  const [loadedRouteId, setLoadedRouteId] = useState<string | null>(null);

  const hasData = Object.keys(data).length > 0;

  // Property impact beyond 3 km has no modelled depreciation, so those points
  // are left out of the clustered layer. That keeps the cluster counts close
  // to the values the layer is actually about.
  const propertyData = useMemo(() => {
    const gj = data.property_impact as GeoJSON.FeatureCollection | undefined;
    if (!gj || !Array.isArray(gj.features)) return gj;
    return {
      ...gj,
      features: gj.features.filter((feature) => {
        const distance = Number(feature.properties?.distance_m);
        return Number.isFinite(distance) && distance <= 3000;
      }),
    };
  }, [data.property_impact]);
  const { tooltip, clickLocation } = useMapInteractions(
    mapRef,
    hasData,
    onFeatureClick,
    onPostcodeClick,
    onAgiClick,
    onCorridorClick,
  );

  const onMapLoad = useCallback(async () => {
    const files = [
      "corridor",
      "corridor_buffered",
      "agi_sites",
      "bvs_sites",
      "construction",
      "gas_network",
      "gas_network_near",
      "cultural_heritage",
      "listed_buildings",
      "env_constraints",
      "env_constraints_fill",
      "topo_sinks",
      "schools",
      "property_impact",
      "viewshed_coastal",
    ];
    const loaded: Record<string, GeoJSON> = {};
    await Promise.all(
      files.map(async (f) => {
        // One missing file used to reject the whole Promise.all and leave the
        // map with no layers at all, which is a hard failure to diagnose from
        // the UI. Skip just the layer that failed to load.
        try {
          const response = await fetch(
            `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/${f}.geojson`,
          );
          if (!response.ok) throw new Error(String(response.status));
          loaded[f] = await response.json();
        } catch (error) {
          console.error(`Could not load layer "${f}"`, error);
        }
      }),
    );
    setData(loaded);
  }, []);

  useEffect(() => {
    if (!ruptureScenarioId) {
      setRuptureData(null);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/rupture/${ruptureScenarioId}.geojson`,
        );
        if (!response.ok) throw new Error(String(response.status));
        const json = await response.json();
        if (!cancelled) setRuptureData(json);
      } catch {
        if (!cancelled) setRuptureData(null);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ruptureScenarioId]);

  // Route-wide rupture point (clicked on the corridor): load its footprint.
  useEffect(() => {
    if (!routeRuptureId) {
      setRouteRuptureData(null);
      setLoadedRouteId(null);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/rupture_route/${routeRuptureId}.geojson`,
        );
        if (!response.ok) throw new Error(String(response.status));
        const json = await response.json();
        if (!cancelled) {
          setRouteRuptureData(json);
          setLoadedRouteId(routeRuptureId);
        }
      } catch {
        if (!cancelled) {
          setRouteRuptureData(null);
          setLoadedRouteId(null);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [routeRuptureId]);

  useEffect(() => {
    if (flyToTarget && mapRef.current) {
      const isMobile = window.innerWidth < 768;
      mapRef.current.flyTo({
        center: [flyToTarget.longitude, flyToTarget.latitude],
        zoom: isMobile ? 13 : 14,
        duration: 2000,
        ...(isMobile && { padding: { top: 0, bottom: window.innerHeight * 0.35, left: 0, right: 0 } }),
      });
    }
  }, [flyToTarget]);

  // When the user picks a footprint, frame it. Padding keeps the cloud clear
  // of the layer panel on the left and the bottom sheet on mobile. A route
  // point only frames once its own contours have loaded, so the map does not
  // jump to the picker's default on the way.
  useEffect(() => {
    const data = routeRuptureId
      ? loadedRouteId === routeRuptureId
        ? routeRuptureData
        : null
      : frameRupture
        ? ruptureData
        : null;
    if (!data || !mapRef.current) return;
    const bounds = boundsOfGeojson(data);
    if (!bounds) return;
    const isMobile = window.innerWidth < 768;
    mapRef.current.fitBounds(bounds, {
      padding: isMobile
        ? { top: 40, bottom: 220, left: 40, right: 40 }
        : { top: 60, bottom: 60, left: 260, right: 60 },
      maxZoom: 14,
      duration: 2000,
    });
  }, [routeRuptureData, ruptureData, routeRuptureId, frameRupture, loadedRouteId]);

  const activeRuptureData = routeRuptureData ?? ruptureData;

  return (
    <div className="relative w-full h-full">
      <MapGL
        ref={mapRef}
        initialViewState={INITIAL_VIEW}
        style={{ width: "100%", height: "100%" }}
        mapStyle={BASEMAP}
        onLoad={onMapLoad}
        interactiveLayerIds={
          [
            hasData && layers.infrastructure && data.agi_sites
              ? "agi-circles"
              : null,
            hasData && layers.infrastructure && data.bvs_sites
              ? "bvs-circles"
              : null,
            layers.construction && data.construction
              ? "construction-fill"
              : null,
            layers.gas && data.gas_network ? "gas-network-fill" : null,
            layers.gas && data.gas_network_near
              ? "gas-network-near-fill"
              : null,
            layers.heritage && data.cultural_heritage
              ? "heritage-fill"
              : null,
            layers.heritage && data.listed_buildings
              ? "heritage-circles"
              : null,
            layers.property && data.property_impact
              ? "property-clusters"
              : null,
            onCorridorClick ? "corridor-fill" : null,
          ].filter((id): id is string => id !== null)
        }
        cursor="auto"
        onMouseEnter={() => {
          if (mapRef.current) {
            mapRef.current.getCanvas().style.cursor = "pointer";
          }
        }}
        onMouseLeave={() => {
          if (mapRef.current) {
            mapRef.current.getCanvas().style.cursor = "";
          }
        }}
      >
        <NavigationControl position="top-right" />

        {hasData && (
          <>
            {/* Layer 1a: Buffer zones. Separate from the corridor toggle
                because their washed-out fills sit over most of the map and
                obscure the rupture cloud. */}
            {layers.buffers && data.corridor_buffered && (
              <Source
                id="corridor-buffered"
                type="geojson"
                data={data.corridor_buffered}
              >
                <Layer
                  id="buffer-2km"
                  type="fill"
                  paint={{ "fill-color": "#FDC700", "fill-opacity": 0.06 }}
                  filter={["==", ["get", "buffer"], "2km"]}
                />
                <Layer
                  id="buffer-2km-line"
                  type="line"
                  paint={{
                    "line-color": "#FDC700",
                    "line-opacity": 0.4,
                    "line-dasharray": [6, 4],
                  }}
                  filter={["==", ["get", "buffer"], "2km"]}
                />
                <Layer
                  id="buffer-1km"
                  type="fill"
                  paint={{ "fill-color": "#FDC700", "fill-opacity": 0.05 }}
                  filter={["==", ["get", "buffer"], "1km"]}
                />
                <Layer
                  id="buffer-1km-line"
                  type="line"
                  paint={{
                    "line-color": "#FDC700",
                    "line-opacity": 0.3,
                    "line-dasharray": [4, 4],
                  }}
                  filter={["==", ["get", "buffer"], "1km"]}
                />
                <Layer
                  id="buffer-500m"
                  type="fill"
                  paint={{ "fill-color": "#FFA500", "fill-opacity": 0.08 }}
                  filter={["==", ["get", "buffer"], "500m"]}
                />
                <Layer
                  id="buffer-500m-line"
                  type="line"
                  paint={{
                    "line-color": "#FFA500",
                    "line-opacity": 0.4,
                    "line-dasharray": [2, 2],
                  }}
                  filter={["==", ["get", "buffer"], "500m"]}
                />
              </Source>
            )}
            {/* Layer 1c: The current project boundary. */}
            {layers.corridor && data.corridor && (
              <Source id="corridor" type="geojson" data={data.corridor}>
                <Layer
                  id="corridor-fill"
                  type="fill"
                  paint={{ "fill-color": "#FF4500", "fill-opacity": 0.3 }}
                />
                <Layer
                  id="corridor-line"
                  type="line"
                  paint={{
                    "line-color": "#FF4500",
                    "line-opacity": 0.8,
                    "line-width": 2,
                  }}
                />
              </Source>
            )}
            {/* Layer 1e: Construction compounds, laydown areas, access
                routes and trenchless working areas. */}
            {layers.construction && data.construction && (
              <Source id="construction" type="geojson" data={data.construction}>
                <Layer
                  id="construction-fill"
                  type="fill"
                  paint={{
                    "fill-color": [
                      "match",
                      ["get", "category"],
                      "main_compounds", "#FB923C",
                      "laydown", "#22D3EE",
                      "trenchless_compounds", "#E879F9",
                      "trenchless_areas", "#FDE047",
                      "access_routes", "#B45309",
                      "road_upgrades", "#E5E7EB",
                      "#9CA3AF",
                    ],
                    "fill-opacity": 0.28,
                  }}
                />
                <Layer
                  id="construction-line"
                  type="line"
                  paint={{
                    "line-color": [
                      "match",
                      ["get", "category"],
                      "main_compounds", "#FB923C",
                      "laydown", "#22D3EE",
                      "trenchless_compounds", "#E879F9",
                      "trenchless_areas", "#FDE047",
                      "access_routes", "#B45309",
                      "road_upgrades", "#E5E7EB",
                      "#9CA3AF",
                    ],
                    "line-opacity": 0.8,
                    "line-width": 1,
                  }}
                />
              </Source>
            )}
            {/* Layer 2: Environmental */}
            {layers.environmental && data.env_constraints && (
              <>
                {/* One union fill means overlapping designations do not stack
                    into darker patches. The per-site source below still owns
                    the outlines, labels and click handling. */}
                {data.env_constraints_fill && (
                  <Source id="env-fill-union" type="geojson" data={data.env_constraints_fill}>
                    <Layer
                      id="env-fill-union"
                      type="fill"
                      paint={{
                        "fill-color": "#22C55E",
                        "fill-opacity": [
                          "interpolate",
                          ["linear"],
                          ["zoom"],
                          10,
                          0.06,
                          13,
                          0.2,
                        ],
                      }}
                    />
                  </Source>
                )}
                <Source id="env" type="geojson" data={data.env_constraints}>
                  {/* Near-zero rather than zero: the layer still has to be
                      queryable so clicking a filled area opens the site card. */}
                  <Layer
                    id="env-fill"
                    type="fill"
                    paint={{
                      "fill-color": "#22C55E",
                      "fill-opacity": 0.01,
                    }}
                  />
                  <Layer
                    id="env-line"
                    type="line"
                    paint={{
                      "line-color": "#22C55E",
                      "line-opacity": [
                        "interpolate",
                        ["linear"],
                        ["zoom"],
                        10,
                        0.3,
                        13,
                        0.7,
                      ],
                      "line-width": 1,
                    }}
                  />
                  <Layer
                    id="env-label"
                    type="symbol"
                    minzoom={11}
                    layout={{
                      "text-field": ["get", "name"],
                      "text-size": 10,
                      "text-allow-overlap": false,
                    }}
                    paint={{
                      "text-color": "#22C55E",
                      "text-halo-color": "#000",
                      "text-halo-width": 1,
                    }}
                  />
                </Source>
              </>
            )}

            {/* Layer 3: Visual Impact */}
            {layers.visual && data.viewshed_coastal && (
              <Source id="viewshed" type="geojson" data={data.viewshed_coastal}>
                <Layer
                  id="viewshed-fill"
                  type="fill"
                  paint={{
                    "fill-color": "#A855F7",
                    "fill-opacity": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      10,
                      0.05,
                      13,
                      0.15,
                    ],
                  }}
                />
                <Layer
                  id="viewshed-line"
                  type="line"
                  paint={{
                    "line-color": "#A855F7",
                    "line-opacity": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      10,
                      0.2,
                      13,
                      0.5,
                    ],
                    "line-width": 1,
                    "line-dasharray": [3, 2],
                  }}
                />
              </Source>
            )}

            {/* Layer 3b: Cultural heritage polygons and listed buildings. */}
            {layers.heritage && data.cultural_heritage && (
              <Source id="heritage" type="geojson" data={data.cultural_heritage}>
                <Layer
                  id="heritage-fill"
                  type="fill"
                  paint={{
                    "fill-color": [
                      "match",
                      ["get", "category"],
                      "scheduled_monuments", "#DC2626",
                      "conservation_areas", "#CBD5E1",
                      "battlefields", "#FDE047",
                      "parks_gardens", "#DB2777",
                      "#A855F7",
                    ],
                    "fill-opacity": 0.18,
                  }}
                />
                <Layer
                  id="heritage-line"
                  type="line"
                  paint={{
                    "line-color": [
                      "match",
                      ["get", "category"],
                      "scheduled_monuments", "#DC2626",
                      "conservation_areas", "#CBD5E1",
                      "battlefields", "#FDE047",
                      "parks_gardens", "#DB2777",
                      "#A855F7",
                    ],
                    "line-opacity": 0.7,
                    "line-width": 1.2,
                  }}
                />
              </Source>
            )}
            {layers.heritage && data.listed_buildings && (
              <Source id="listed" type="geojson" data={data.listed_buildings}>
                <Layer
                  id="heritage-circles"
                  type="circle"
                  minzoom={10}
                  paint={{
                    "circle-radius": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      9,
                      2.5,
                      12,
                      5,
                    ],
                    "circle-color": [
                      "match",
                      ["get", "grade"],
                      "I", "#DC2626",
                      "II*", "#F59E0B",
                      "#FDE047",
                    ],
                    "circle-opacity": 0.8,
                    "circle-stroke-color": "#111",
                    "circle-stroke-width": 0.5,
                  }}
                />
              </Source>
            )}
            {/* Layer 3c: National Gas transmission pipelines. The near
                layer overlays the stretches within 1 km of the boundary. */}
            {layers.gas && data.gas_network && (
              <Source id="gas" type="geojson" data={data.gas_network}>
                <Layer
                  id="gas-network-line"
                  type="line"
                  paint={{
                    "line-color": "#38BDF8",
                    "line-opacity": 0.75,
                    "line-width": 2,
                  }}
                />
                <Layer
                  id="gas-network-fill"
                  type="fill"
                  paint={{
                    "fill-color": "#38BDF8",
                    "fill-opacity": 0.35,
                  }}
                />
              </Source>
            )}
            {layers.gas && data.gas_network_near && (
              <Source id="gas-near" type="geojson" data={data.gas_network_near}>
                <Layer
                  id="gas-network-near-line"
                  type="line"
                  paint={{
                    "line-color": "#F43F5E",
                    "line-opacity": 0.95,
                    "line-width": 3,
                  }}
                />
                <Layer
                  id="gas-network-near-fill"
                  type="fill"
                  paint={{
                    "fill-color": "#F43F5E",
                    "fill-opacity": 0.55,
                  }}
                />
              </Source>
            )}
            {/* Layer 4: CO2 Sinks */}
            {layers.safety && data.topo_sinks && (
              <Source id="sinks" type="geojson" data={data.topo_sinks}>
                <Layer
                  id="sinks-fill"
                  type="fill"
                  paint={{
                    "fill-color": "#DC2626",
                    "fill-opacity": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      10,
                      0.04,
                      12,
                      0.15,
                      14,
                      0.3,
                    ],
                  }}
                />
                <Layer
                  id="sinks-line"
                  type="line"
                  minzoom={12}
                  paint={{
                    "line-color": "#DC2626",
                    "line-opacity": 0.5,
                    "line-width": 1,
                  }}
                />
              </Source>
            )}

            {/* Layer 4b: Rupture CO2 cloud. Drawn above terrain layers but
                below point markers so schools and AGIs stay clickable.
                Thresholds are nested, so paint widest first. */}
            {layers.rupture && activeRuptureData && (
              <Source id="rupture" type="geojson" data={activeRuptureData}>
                <Layer
                  id="rupture-4pct-fill"
                  type="fill"
                  filter={["==", ["get", "threshold_pct"], 4]}
                  paint={{ "fill-color": "#F97316", "fill-opacity": 0.25 }}
                />
                <Layer
                  id="rupture-4pct-line"
                  type="line"
                  filter={["==", ["get", "threshold_pct"], 4]}
                  paint={{
                    "line-color": "#F97316",
                    "line-width": 1.5,
                    "line-opacity": 0.9,
                  }}
                />
                <Layer
                  id="rupture-7pct-fill"
                  type="fill"
                  filter={["==", ["get", "threshold_pct"], 7]}
                  paint={{ "fill-color": "#EF4444", "fill-opacity": 0.3 }}
                />
                <Layer
                  id="rupture-10pct-fill"
                  type="fill"
                  filter={["==", ["get", "threshold_pct"], 10]}
                  paint={{ "fill-color": "#B91C1C", "fill-opacity": 0.45 }}
                />
              </Source>
            )}

            {/* Layer 5: Schools */}
            {layers.schools && data.schools && (
              <Source id="schools" type="geojson" data={data.schools}>
                <Layer
                  id="schools-circles"
                  type="circle"
                  paint={{
                    "circle-radius": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      10,
                      3,
                      13,
                      6,
                    ],
                    "circle-color": "#FBBF24",
                    "circle-stroke-color": "#000",
                    "circle-stroke-width": 1,
                  }}
                />
                <Layer
                  id="schools-labels"
                  type="symbol"
                  minzoom={11}
                  layout={{
                    "text-field": ["get", "name"],
                    "text-size": 9,
                    "text-offset": [0, 1.3],
                  }}
                  paint={{
                    "text-color": "#FBBF24",
                    "text-halo-color": "#000",
                    "text-halo-width": 1,
                  }}
                />
              </Source>
            )}

            {/* Layer 6: Property Values. Clustered at low zoom; individual
                postcodes appear once the map is zoomed in. Only postcodes
                within 3 km are included, because beyond that the estimate is
                zero. */}
            {layers.property && propertyData && (
              <Source
                id="property"
                type="geojson"
                data={propertyData}
                cluster
                clusterRadius={80}
                clusterMaxZoom={13}
              >
                <Layer
                  id="property-clusters"
                  type="circle"
                  filter={["has", "point_count"]}
                  paint={{
                    "circle-color": "#3B82F6",
                    "circle-opacity": 0.8,
                    "circle-radius": [
                      "step",
                      ["get", "point_count"],
                      10,
                      10,
                      13,
                      50,
                      17,
                      200,
                      22,
                    ],
                    "circle-stroke-color": "#FFF",
                    "circle-stroke-width": 1,
                  }}
                />
                <Layer
                  id="property-cluster-count"
                  type="symbol"
                  filter={["has", "point_count"]}
                  layout={{
                    "text-field": ["get", "point_count_abbreviated"],
                    "text-size": 10,
                    "text-allow-overlap": true,
                  }}
                  paint={{
                    "text-color": "#FFF",
                    "text-halo-color": "#000",
                    "text-halo-width": 1,
                  }}
                />
                <Layer
                  id="property-circles"
                  type="circle"
                  paint={{
                    "circle-radius": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      10,
                      4,
                      13,
                      7,
                    ],
                    "circle-color": [
                      "interpolate",
                      ["linear"],
                      ["get", "depreciation_pct"],
                      -15,
                      "#991B1B",
                      -10,
                      "#EF4444",
                      -5,
                      "#F59E0B",
                      0,
                      "#3B82F6",
                    ],
                    "circle-stroke-color": "#FFF",
                    "circle-stroke-width": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      10,
                      0.5,
                      13,
                      1,
                    ],
                    "circle-opacity": 0.8,
                  }}
                  filter={[
                    "all",
                    ["!", ["has", "point_count"]],
                    [
                      "<=",
                      ["get", "distance_m"],
                      ["step", ["zoom"], 1000, 11, 3000, 12, 8000, 13, 20000],
                    ],
                  ]}
                />
                <Layer
                  id="property-labels"
                  type="symbol"
                  minzoom={13}
                  filter={[
                    "all",
                    ["!", ["has", "point_count"]],
                    [
                      "<=",
                      ["get", "distance_m"],
                      ["step", ["zoom"], 1000, 11, 3000, 12, 8000, 13, 20000],
                    ],
                  ]}
                  layout={{
                    "text-field": [
                      "concat",
                      ["get", "postcode"],
                      "\n",
                      ["to-string", ["get", "depreciation_pct"]],
                      "%",
                    ],
                    "text-size": 9,
                    "text-offset": [0, 1.8],
                  }}
                  paint={{
                    "text-color": "#FFF",
                    "text-halo-color": "#000",
                    "text-halo-width": 1,
                  }}
                />
              </Source>
            )}

            {/* AGI Sites — rendered last so they're always on top */}
            {layers.infrastructure && data.agi_sites && (
              <Source id="agis" type="geojson" data={data.agi_sites}>
                <Layer
                  id="agi-pulse"
                  type="circle"
                  filter={["in", ["get", "name"], ["literal", ["Coastal AGI", "Hope AGI", "Tunstead AGI"]]]}
                  paint={{
                    "circle-radius": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      9,
                      16,
                      12,
                      28,
                    ],
                    "circle-color": "transparent",
                    "circle-stroke-color": [
                      "match",
                      ["get", "name"],
                      "Coastal AGI", "#FF0000",
                      "#FF6600",
                    ],
                    "circle-stroke-width": 2,
                    "circle-stroke-opacity": 0.4,
                  }}
                />
                <Layer
                  id="agi-circles"
                  type="circle"
                  paint={{
                    "circle-radius": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      9,
                      8,
                      12,
                      14,
                    ],
                    "circle-color": [
                      "match",
                      ["get", "name"],
                      "Coastal AGI", "#FF0000",
                      "Hope AGI", "#FF6600",
                      "Tunstead AGI", "#FF6600",
                      "#FDC700",
                    ],
                    "circle-stroke-color": "#FFF",
                    "circle-stroke-width": 3,
                  }}
                />
                <Layer
                  id="agi-labels"
                  type="symbol"
                  layout={{
                    "text-field": ["get", "name"],
                    "text-size": 12,
                    "text-offset": [0, 1.8],
                    "text-allow-overlap": true,
                    "text-font": ["Open Sans Bold", "Arial Unicode MS Bold"],
                  }}
                  paint={{
                    "text-color": "#FFF",
                    "text-halo-color": "#000",
                    "text-halo-width": 2,
                  }}
                />
              </Source>
            )}

            {/* Block valve stations, published with the November 2026 AGIs.
                The labels start at zoom 11, when there is room for them. */}
            {layers.infrastructure && data.bvs_sites && (
              <Source id="bvs" type="geojson" data={data.bvs_sites}>
                <Layer
                  id="bvs-circles"
                  type="circle"
                  paint={{
                    "circle-radius": [
                      "interpolate",
                      ["linear"],
                      ["zoom"],
                      9,
                      5,
                      12,
                      8,
                      14,
                      10,
                    ],
                    "circle-color": "#34D399",
                    "circle-opacity": 0.95,
                    "circle-stroke-color": "#052E2B",
                    "circle-stroke-width": 2,
                  }}
                />
                <Layer
                  id="bvs-labels"
                  type="symbol"
                  minzoom={11}
                  layout={{
                    "text-field": ["get", "name"],
                    "text-size": 10,
                    "text-offset": [0, 1.7],
                    "text-allow-overlap": false,
                    "text-font": ["Open Sans Bold", "Arial Unicode MS Bold"],
                  }}
                  paint={{
                    "text-color": "#34D399",
                    "text-halo-color": "#000",
                    "text-halo-width": 1.5,
                  }}
                />
              </Source>
            )}
          </>
        )}

        {highlightLocation && (
          <HighlightMarker
            longitude={highlightLocation.longitude}
            latitude={highlightLocation.latitude}
          />
        )}

        {clickLocation && !highlightLocation && (
          <Marker
            longitude={clickLocation.longitude}
            latitude={clickLocation.latitude}
            anchor="center"
          >
            <div className="w-4 h-4 rounded-full border-2 border-white shadow-lg bg-white/20" />
          </Marker>
        )}
      </MapGL>

      <MapTooltip tooltip={tooltip} />
    </div>
  );
}

export { type ClickedFeature } from "./map-layers";
