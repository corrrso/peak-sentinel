import { useRef, useState, useEffect } from "react";
import type { MapRef } from "react-map-gl/maplibre";
import type { TooltipInfo } from "../components/MapTooltip";
import {
  LAYER_INFO,
  collapseNestedLayers,
  type ClickedFeature,
} from "../components/map-layers";

const KNOWN_LAYER_IDS = new Set(Object.keys(LAYER_INFO));

/** Hover dwell before the tooltip opens. Long enough that crossing the map to
 *  reach a control does not flash tooltips on the way, short enough that
 *  pointing at something feels like it answers immediately. */
const HOVER_DELAY_MS = 250;

export default function useMapInteractions(
  mapRef: React.RefObject<MapRef | null>,
  dataLoaded: boolean,
  onFeatureClick?: (feature: ClickedFeature | null) => void,
  onPostcodeClick?: (postcode: string, coords: { longitude: number; latitude: number }) => void,
  onAgiClick?: (agiName: string) => boolean,
  onCorridorClick?: (lng: number, lat: number) => void,
) {
  const [tooltip, setTooltip] = useState<TooltipInfo>(null);
  const [clickLocation, setClickLocation] = useState<{
    longitude: number;
    latitude: number;
  } | null>(null);
  const hoverTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onFeatureClickRef = useRef(onFeatureClick);
  const onPostcodeClickRef = useRef(onPostcodeClick);
  const onAgiClickRef = useRef(onAgiClick);
  const onCorridorClickRef = useRef(onCorridorClick);

  useEffect(() => {
    onFeatureClickRef.current = onFeatureClick;
  }, [onFeatureClick]);

  useEffect(() => {
    onPostcodeClickRef.current = onPostcodeClick;
  }, [onPostcodeClick]);

  useEffect(() => {
    onAgiClickRef.current = onAgiClick;
  }, [onAgiClick]);

  useEffect(() => {
    onCorridorClickRef.current = onCorridorClick;
  }, [onCorridorClick]);

  useEffect(() => {
    const map = mapRef.current?.getMap();
    if (!map) return;

    // Touch screens have no hover, so a tap has to open the tooltip.
    const isTouch = window.matchMedia("(pointer: coarse)").matches;

    const onMove = (event: maplibregl.MapMouseEvent) => {
      if (hoverTimerRef.current) {
        clearTimeout(hoverTimerRef.current);
        hoverTimerRef.current = null;
      }
      setTooltip(null);

      const features = map.queryRenderedFeatures(event.point);
      if (!features || features.length === 0) return;

      const matched = features.filter((f) => KNOWN_LAYER_IDS.has(f.layer.id));
      if (matched.length === 0) return;

      const px = event.point.x;
      const py = event.point.y;

      hoverTimerRef.current = setTimeout(() => {
        const visible = new Set(
          collapseNestedLayers(matched.map((f) => f.layer.id)),
        );
        const seen = new Set<string>();
        const items: { label: string; color: string; detail?: string }[] = [];
        for (const f of matched) {
          const layerId = f.layer.id;
          const info = LAYER_INFO[layerId];
          if (!info || seen.has(layerId) || !visible.has(layerId)) continue;
          seen.add(layerId);
          const detail = info.detail
            ? info.detail((f.properties || {}) as Record<string, unknown>)
            : undefined;
          items.push({ label: info.label, color: info.color, detail });
        }
        if (items.length > 0) {
          setTooltip({ x: px, y: py, items });
        }
      }, HOVER_DELAY_MS);
    };

    const onLeave = () => {
      if (hoverTimerRef.current) {
        clearTimeout(hoverTimerRef.current);
        hoverTimerRef.current = null;
      }
      setTooltip(null);
    };

    const onClick = (event: maplibregl.MapMouseEvent) => {
      setTooltip(null);
      if (hoverTimerRef.current) {
        clearTimeout(hoverTimerRef.current);
        hoverTimerRef.current = null;
      }

      const CLICK_RADIUS = 25;
      const bbox: [maplibregl.PointLike, maplibregl.PointLike] = [
        [event.point.x - CLICK_RADIUS, event.point.y - CLICK_RADIUS],
        [event.point.x + CLICK_RADIUS, event.point.y + CLICK_RADIUS],
      ];

      // AGI-layer priority: notify callback, but only skip generic handling
      // if the callback returns true (hotspot found and modal opened)
      const hasAgiLayer = !!map.getLayer("agi-circles");
      const agiFeatures = hasAgiLayer
        ? map.queryRenderedFeatures(event.point, { layers: ["agi-circles"] })
        : [];
      if (agiFeatures.length > 0 && agiFeatures[0].properties?.name) {
        const name = String(agiFeatures[0].properties.name);
        if (onAgiClickRef.current) {
          const consumed = onAgiClickRef.current(name);
          if (consumed) return;
        }
      }

      // Clustered property values: clicking a cluster zooms in so it breaks
      // apart, which is the standard cluster interaction.
      const hasPropertyClusters = !!map.getLayer("property-clusters");
      const clusterFeatures = hasPropertyClusters
        ? map.queryRenderedFeatures(event.point, {
            layers: ["property-clusters"],
          })
        : [];
      if (clusterFeatures.length > 0) {
        map.easeTo({
          center: event.lngLat,
          zoom: Math.min(map.getZoom() + 2, 15),
          duration: 500,
        });
        return;
      }

      // Rupture mode: any click on the map snaps to the nearest pre-computed
      // rupture point, whether or not it lands on the drawn corridor.
      if (onCorridorClickRef.current) {
        setClickLocation({ longitude: event.lngLat.lng, latitude: event.lngLat.lat });
        onCorridorClickRef.current(event.lngLat.lng, event.lngLat.lat);
        return;
      }

      const hasPropertyLayer = !!map.getLayer("property-circles");
      const propertyFeatures = hasPropertyLayer
        ? map.queryRenderedFeatures(bbox, { layers: ["property-circles"] })
        : [];
      if (propertyFeatures && propertyFeatures.length > 0) {
        let closest = propertyFeatures[0];
        let closestDistance = Infinity;
        for (const f of propertyFeatures) {
          const props = f.properties as Record<string, unknown>;
          const fLon = Number(props.lon);
          const fLat = Number(props.lat);
          if (!Number.isNaN(fLon) && !Number.isNaN(fLat)) {
            const projected = map.project([fLon, fLat]);
            const dx = projected.x - event.point.x;
            const dy = projected.y - event.point.y;
            const distance = dx * dx + dy * dy;
            if (distance < closestDistance) {
              closestDistance = distance;
              closest = f;
            }
          }
        }
        const props = closest.properties as Record<string, unknown>;
        const postcode = String(props.postcode || "");
        const lon = Number(props.lon);
        const lat = Number(props.lat);
        if (postcode && !Number.isNaN(lon) && !Number.isNaN(lat)) {
          setClickLocation(null);
          onPostcodeClickRef.current?.(postcode, { longitude: lon, latitude: lat });
          return;
        }
      }

      const features = map.queryRenderedFeatures(event.point);
      const known = features?.filter((f) => KNOWN_LAYER_IDS.has(f.layer.id));
      const visibleIds = new Set(
        collapseNestedLayers((known ?? []).map((f) => f.layer.id)),
      );
      const matched = known?.filter((f) => visibleIds.has(f.layer.id));

      if (matched && matched.length > 0) {
        const f = matched[0];
        const info = LAYER_INFO[f.layer.id];
        if (info) {
          const properties = (f.properties || {}) as Record<string, unknown>;
          if (isTouch && f.layer.id.startsWith("rupture-")) {
            // Tapping the cloud opens the tooltip with the effect
            // explanation; the bottom sheet is covered by the rupture panel.
            setTooltip({
              x: event.point.x,
              y: event.point.y,
              items: [
                {
                  label: info.label,
                  color: info.color,
                  detail: info.detail?.(properties),
                },
              ],
            });
            setClickLocation(null);
            onFeatureClickRef.current?.(null);
          } else {
            setClickLocation({ longitude: event.lngLat.lng, latitude: event.lngLat.lat });
            onFeatureClickRef.current?.({
              layerId: f.layer.id,
              layerLabel: info.label,
              color: info.color,
              detail: info.detail?.(properties),
              properties,
              longitude: event.lngLat.lng,
              latitude: event.lngLat.lat,
            });
          }
        }
      } else {
        setClickLocation(null);
        onFeatureClickRef.current?.(null);
      }
    };

    map.on("mousemove", onMove);
    map.on("mouseout", onLeave);
    map.on("click", onClick);

    return () => {
      map.off("mousemove", onMove);
      map.off("mouseout", onLeave);
      map.off("click", onClick);
      if (hoverTimerRef.current) clearTimeout(hoverTimerRef.current);
    };
  }, [dataLoaded]);

  return { tooltip, clickLocation };
}
